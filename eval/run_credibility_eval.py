"""Evaluate the site-type rules on the hand-labelled credibility set.

    uv run python eval/run_credibility_eval.py --split dev
    uv run python eval/run_credibility_eval.py --split test --confirm-test

Items are real URLs from AttributionBench references, labelled by a person
following eval/credibility/GUIDELINES.md. Only the URL is used (no page text
is fetched), so this measures the site-type signal, the largest part of the
score. test needs --confirm-test.
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from common import REPO, RESULTS_DIR, command_line

from groundcheck import __version__
from groundcheck.credibility import classify, score_source
from groundcheck.evaluation.credibility import credibility_metrics
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import sha256_of
from groundcheck.evaluation.splits import write_json, write_jsonl

ITEMS_DIR = REPO / "eval" / "credibility"


def summary(run: dict[str, Any]) -> str:
    met = run["metrics"]

    def fmt(key: str) -> str:
        i = met[key]
        return f"{i['value']:.3f} [{i['ci_low']:.3f}, {i['ci_high']:.3f}]"

    lines = [
        f"# credibility / {run['split']} / site-type rules",
        "",
        f"Date: {run['date']} · n = {met['n_items']} URLs · "
        f"commit `{run['git']['commit'][:7]}`{' (dirty)' if run['git']['dirty'] else ''}",
        "",
        f"Command: `{run['command']}`",
        "",
        "| Metric | Value [95% CI] |",
        "|---|---|",
        f"| Accuracy (site type) | {fmt('accuracy')} |",
        f"| Macro-F1 over gold types | {fmt('macro_f1')} |",
        f'| Coverage (rules name a type, not "other") | {fmt("coverage")} |',
        f"| Precision when a type is named | {fmt('precision_when_asserting')} |",
        f"| Level accuracy (URL only: high / medium / low) | {fmt('level_accuracy')} |",
        "",
        "| Type | Gold n | Predicted n | Precision | Recall |",
        "|---|---|---|---|---|",
    ]

    def num(x: float | None) -> str:
        return "–" if x is None else f"{x:.2f}"

    for label, c in met["per_class"].items():
        lines.append(
            f"| {label} | {c['n_gold']} | {c['n_pred']} | {num(c['precision'])} "
            f"| {num(c['recall'])} |"
        )
    lines += ["", "Errors (gold -> predicted):", ""]
    lines += [f"- {k}: {v}" for k, v in met["confusions"].items()] or ["- none"]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--confirm-test", action="store_true")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    if args.split == "test" and not args.confirm_test:
        sys.exit("refusing to run on test without --confirm-test")

    git = git_state()
    path = ITEMS_DIR / f"{args.split}.jsonl"
    items = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    started = dt.datetime.now(dt.UTC)
    predictions = []
    for item in items:
        site = classify(item["url"])
        score = score_source(item["url"])  # URL only: no page text
        predictions.append(
            {
                "id": item["id"],
                "url": item["url"],
                "gold": item["site_type"],
                "pred": site.site_type.value,
                "rule": site.rule,
                "score": score.score,
                "level": score.level.value,
                "correct": site.site_type.value == item["site_type"],
            }
        )
    run = {
        "date": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "credibility",
        "split": args.split,
        "data": {"file": str(path.relative_to(REPO)), "sha256": sha256_of(path)},
        "groundcheck_version": __version__,
        "git": git,
        "command": command_line(),
        "hardware": hardware(),
        "metrics": credibility_metrics(
            [p["gold"] for p in predictions], [p["pred"] for p in predictions]
        ),
    }
    out = args.results_dir / f"{started:%Y-%m-%d}_credibility_{args.split}"
    write_json(out / "run.json", run)
    write_jsonl(out / "predictions.jsonl", predictions)
    (out / "summary.md").write_text(summary(run))
    print(summary(run))
    print(f"results written to {out.relative_to(REPO) if out.is_relative_to(REPO) else out}")


if __name__ == "__main__":
    main()
