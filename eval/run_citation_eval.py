"""Evaluate the per-citation support check on AttributionBench and record the run.

    uv run python eval/run_citation_eval.py --verifier nli --split dev
    uv run python eval/run_citation_eval.py --verifier nli --split test --confirm-test

For each claim, the verifier reads only the text the answer cited for it; the
run scores whether "supports / does not support" matches the human label.
Data (12 MB) is downloaded on first use, pinned by revision and checksum.
test and test_ood need --confirm-test.
"""

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any

from common import RAW_DIR, REPO, RESULTS_DIR, command_line

from groundcheck import __version__
from groundcheck.config import get_settings
from groundcheck.evaluation.citation import citation_metrics
from groundcheck.evaluation.datasets import attribution_bench
from groundcheck.evaluation.runner import git_state, hardware, predict
from groundcheck.evaluation.sources import RAW_FILES, download
from groundcheck.evaluation.splits import write_json, write_jsonl
from groundcheck.verifiers.factory import LLM_VERIFIERS, VERIFIERS, make_verifier


def summary(run: dict[str, Any]) -> str:
    met = run["metrics"]

    def fmt(key: str) -> str:
        i = met[key]
        return f"{i['value']:.3f} [{i['ci_low']:.3f}, {i['ci_high']:.3f}]"

    lines = [
        f"# attribution_bench / {run['split']} / {run['verifier']['name']}",
        "",
        f"Date: {run['date']} · n = {met['n_examples']} citations in {met['n_groups']} groups · "
        f"commit `{run['git']['commit'][:7]}`{' (dirty)' if run['git']['dirty'] else ''}",
        "",
        f"Command: `{run['command']}`",
        "",
        "| Metric | Value [95% CI] |",
        "|---|---|",
        f"| Macro-F1 (supports / does not) | {fmt('macro_f1')} |",
        f"| Accuracy | {fmt('accuracy')} |",
        f"| Support precision | {fmt('support_precision')} |",
        f"| Support recall | {fmt('support_recall')} |",
        f"| Flag precision (does not support) | {fmt('flag_precision')} |",
        f"| Flag recall (does not support) | {fmt('flag_recall')} |",
        f"| Citation precision, estimated | {fmt('estimated_citation_precision')} |",
        f"| Citation precision, human | {fmt('human_citation_precision')} |",
        f"| Latency per citation, mean / p95 | {met['latency_ms_per_claim']['mean']:.1f} / "
        f"{met['latency_ms_per_claim']['p95']:.1f} ms |",
        "",
        "| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |",
        "|---|---|---|---|---|",
    ]
    for name, s in met["by_subset"].items():
        lines.append(
            f"| {name} | {s['n_examples']} | {s['macro_f1']:.3f} | {s['accuracy']:.3f} "
            f"| {s['estimated_citation_precision']:.3f} |"
        )
    lines += ["", f"Hardware: {run['hardware']['cpu']}, {run['hardware']['logical_cpus']} CPUs", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    names = [v for v in VERIFIERS if v not in LLM_VERIFIERS]  # paid runs not wired here yet
    parser.add_argument("--verifier", choices=names, required=True)
    parser.add_argument("--split", choices=attribution_bench.SPLITS, required=True)
    parser.add_argument("--confirm-test", action="store_true")
    parser.add_argument("--limit", type=int, help="first N examples only (smoke tests)")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    if args.split != "dev" and not args.confirm_test:
        sys.exit(f"refusing to run on {args.split} without --confirm-test")

    git = git_state()  # before any work: the commit whose code runs
    key = attribution_bench.raw_key(args.split)
    download(key, RAW_DIR)
    examples = attribution_bench.load(args.split, RAW_DIR)[: args.limit or None]
    verifier = make_verifier(args.verifier, get_settings())
    started = dt.datetime.now(dt.UTC)
    predictions = predict(examples, verifier)
    run = {
        "date": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "attribution_bench",
        "split": args.split,
        "data": {"file": key, "url": RAW_FILES[key].url, "sha256": RAW_FILES[key].sha256},
        "verifier": {
            "name": verifier.name,
            "version": verifier.version,
            "params": verifier.params(),
        },
        "groundcheck_version": __version__,
        "git": git,
        "command": command_line(),
        "hardware": hardware(),
        "wall_seconds": (dt.datetime.now(dt.UTC) - started).total_seconds(),
        "metrics": citation_metrics(predictions),
    }
    out = args.results_dir / f"{started:%Y-%m-%d}_citation_{args.split}_{verifier.name}"
    write_json(out / "run.json", run)
    write_jsonl(out / "predictions.jsonl", (p.model_dump(mode="json") for p in predictions))
    (out / "summary.md").write_text(summary(run))
    print(summary(run))
    print(f"results written to {out.relative_to(REPO) if out.is_relative_to(REPO) else out}")


if __name__ == "__main__":
    main()
