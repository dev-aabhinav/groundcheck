"""Choose how the default verifier reads its evidence (M8), on DEV only.

    uv run python eval/tune_evidence.py

Motivation: eval/results/2026-12-16_error_analysis_ragtruth_dev. Of 424 missed
supported claims on RAGTruth dev, 44 were entailed by one selected passage on
its own but not by the five passages joined, and 93 had at least half of their
five passages filled with JSON punctuation such as "{" or "},".

The rule below was written and committed before any candidate was scored.

1. Model and retrieval stay as they are: nli-deberta-v3-xsmall-int8,
   bm25-rerank, top 5 passages. Four candidates:
   - baseline: concat, all passages (today's default)
   - skip: concat, passages without real words dropped before ranking
   - hybrid: hybrid mode (entailment = max(joined, best single passage);
     contradiction from the joined premise), all passages
   - hybrid+skip: both changes
2. Each candidate gets its own thresholds, chosen exactly as in
   eval/tune_nli.py: the grid 0.05..0.95 for both, best mean macro-F1 over
   FEVER dev and RAGTruth dev, ties to the first in grid order.
3. A candidate passes only if, against the baseline:
   a. the paired group-bootstrap 95% interval (1,000 resamples, seed 0) of
      its RAGTruth dev macro-F1 minus the baseline's lies above 0;
   b. its FEVER dev macro-F1 is at most 0.01 below the baseline's;
   c. its RAGTruth dev flag F1 (not-supported as the positive class) is not
      below the baseline's;
   d. its mean model time per claim is at most 3x the baseline's.
4. Among passing candidates, the best mean macro-F1 wins; one within 0.005
   of it that changes less (order: skip, hybrid, hybrid+skip) wins instead.
   If none passes, the default stays and the result is reported as negative.
5. The cascade's escalation threshold is recomputed for the winner with
   eval/tune_nli.py's rule 5 (largest value sending at most 25% of dev
   claims to the LLM judge).
6. After this script: if a candidate won, the test split is run once
   (FEVER, RAGTruth, and the citation check's AttributionBench test and
   test_ood) and reported whatever it shows. The citation check uses the
   default verifier, so its dev run is repeated first; if its dev macro-F1
   falls more than 0.02 below the M5 run, the citation check keeps the old
   configuration.

Outputs: eval/configs/evidence.json (read by tests/test_verifier_factory.py)
and eval/results/<date>_tuning_evidence_dev/. Scores are cached in
data/derived/nli_scores/m8/ (git-ignored).
"""

import argparse
import dataclasses
import datetime as dt
import json
import time
from typing import Any

import numpy as np
from common import CONFIGS_DIR, RAW_DIR, REPO, RESULTS_DIR, SPLITS_DIR, command_line
from tune_nli import (
    CACHE,
    DATASETS,
    ESCALATION_GRID,
    GRID,
    MAX_ESCALATION,
    confidences,
    labels_for,
)

from groundcheck import __version__
from groundcheck.config import get_settings
from groundcheck.evaluation import metrics as m
from groundcheck.evaluation.bootstrap import IndexArray, bootstrap
from groundcheck.evaluation.datasets import load_split, manifest_path
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import sha256_of
from groundcheck.evaluation.splits import write_json
from groundcheck.evaluation.types import EvalExample
from groundcheck.retrieval.factory import DEFAULT_RANKER, make_ranker
from groundcheck.retrieval.models import NLIModel
from groundcheck.verifiers.evidence import EvidenceSelector, Selected
from groundcheck.verifiers.factory import DEFAULT_NLI, NLI_CONFIGS
from groundcheck.verifiers.nli import Mode, NLIVerifier

M8_CACHE = CACHE / "m8"
# (name, mode, skip_wordless), in the order of rule 4 ("changes less" first).
CANDIDATES: list[tuple[str, Mode, bool]] = [
    ("baseline", "concat", False),
    ("skip", "concat", True),
    ("hybrid", "hybrid", False),
    ("hybrid+skip", "hybrid", True),
]
FEVER_TOLERANCE = 0.01
SLOWDOWN_LIMIT = 3.0
SIMPLER_WITHIN = 0.005
RESAMPLES = 1000

Scores = tuple[np.ndarray, np.ndarray, np.ndarray]


def select_all(
    dataset: str, examples: list[EvalExample], selector: EvidenceSelector
) -> list[list[Selected]]:
    tag = "skip" if selector.skip_wordless else "all"
    path = M8_CACHE / f"selected_{tag}_{dataset}_dev.jsonl"
    if path.exists():
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        return [[Selected(**s) for s in row["selected"]] for row in rows]
    out = [selector.select(ex.claim, ex.evidence) for ex in examples]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for ex, chosen in zip(examples, out, strict=True):
            row = {"id": ex.id, "selected": [dataclasses.asdict(s) for s in chosen]}
            f.write(json.dumps(row) + "\n")
    return out


def score_all(
    verifier: NLIVerifier, tag: str, examples: list[EvalExample], chosen: list[list[Selected]]
) -> Scores:
    """P(entailment), P(contradiction), model ms per claim; cached per candidate."""
    path = M8_CACHE / f"{tag}.json"
    if path.exists():
        cached = json.loads(path.read_text())
        return tuple(np.array(cached[k]) for k in ("entailment", "contradiction", "ms"))  # type: ignore[return-value]
    e, c, ms = [], [], []
    for ex, sel in zip(examples, chosen, strict=True):
        start = time.perf_counter()
        s = verifier.score_selected(ex.claim, sel)
        ms.append((time.perf_counter() - start) * 1000)
        e.append(s.entailment)
        c.append(s.contradiction)
    write_json(path, {"entailment": e, "contradiction": c, "ms": ms})
    return np.array(e), np.array(c), np.array(ms)


def tune(gold: dict[str, np.ndarray], scored: dict[str, Scores]) -> dict[str, Any]:
    """Rule 2: the same grid and objective as eval/tune_nli.py."""
    best: dict[str, Any] | None = None
    for t_s in GRID:
        for t_c in GRID:
            f1 = {
                d: m.macro_f1(gold[d], labels_for(scored[d][0], scored[d][1], t_s, t_c))
                for d in DATASETS
            }
            mean = sum(f1.values()) / len(f1)
            if best is None or mean > best["mean_macro_f1"]:
                best = {
                    "support_threshold": t_s,
                    "contradict_threshold": t_c,
                    "macro_f1": f1,
                    "mean_macro_f1": mean,
                }
    assert best is not None
    return best


def paired_macro_f1(
    gold: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray, groups: list[str]
) -> dict[str, float]:
    """Rule 3a: group bootstrap of macro-F1(A) - macro-F1(B) on the same resamples."""

    def diff(idx: IndexArray) -> dict[str, float]:
        return {"diff": m.macro_f1(gold[idx], pred_a[idx]) - m.macro_f1(gold[idx], pred_b[idx])}

    i = bootstrap(diff, groups, n_resamples=RESAMPLES)["diff"]
    return {"value": i.value, "ci_low": i.low, "ci_high": i.high}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", default="", help="suffix for the run folder (re-runs)")
    args = parser.parse_args()
    settings = get_settings()
    git = git_state()  # recorded before any work
    config = NLI_CONFIGS[DEFAULT_NLI]
    model = NLIModel(config.model, settings.model_dir)
    ranker = make_ranker(DEFAULT_RANKER, settings.model_dir)
    examples = {d: load_split(d, "dev", SPLITS_DIR, RAW_DIR) for d in DATASETS}
    gold = {d: m.encode([ex.label for ex in examples[d]]) for d in DATASETS}
    groups = [ex.group for ex in examples["ragtruth"]]

    results: list[dict[str, Any]] = []
    preds: dict[str, dict[str, np.ndarray]] = {}
    scores: dict[str, dict[str, Scores]] = {}
    for name, mode, skip in CANDIDATES:
        selector = EvidenceSelector(ranker, skip_wordless=skip)
        verifier = NLIVerifier(name, model, selector, mode=mode)
        scored = {}
        for d in DATASETS:
            chosen = select_all(d, examples[d], selector)
            tag = f"{model.name}_{mode}_{'skip' if skip else 'all'}_{d}_dev"
            scored[d] = score_all(verifier, tag, examples[d], chosen)
        best = tune(gold, scored)
        t_s, t_c = best["support_threshold"], best["contradict_threshold"]
        preds[name] = {d: labels_for(scored[d][0], scored[d][1], t_s, t_c) for d in DATASETS}
        scores[name] = scored
        ms = np.concatenate([scored[d][2] for d in DATASETS])
        flags = m.flag_scores(gold["ragtruth"], preds[name]["ragtruth"])
        results.append(
            {
                "name": name,
                "mode": mode,
                "skip_wordless": skip,
                **best,
                "ragtruth_flag": flags,
                "ragtruth_accuracy": m.accuracy(gold["ragtruth"], preds[name]["ragtruth"]),
                "model_ms_mean": float(ms.mean()),
                "model_ms_p95": float(np.percentile(ms, 95)),
            }
        )
        print(f"{name:12} mean F1 {best['mean_macro_f1']:.3f} t=({t_s}, {t_c}) {ms.mean():.0f} ms")

    base = results[0]
    for r in results[1:]:
        r["ragtruth_macro_f1_vs_baseline"] = paired_macro_f1(
            gold["ragtruth"], preds[r["name"]]["ragtruth"], preds["baseline"]["ragtruth"], groups
        )
        r["gates"] = {
            "a_ragtruth_interval_above_0": r["ragtruth_macro_f1_vs_baseline"]["ci_low"] > 0,
            "b_fever_within_tolerance": r["macro_f1"]["fever"]
            >= base["macro_f1"]["fever"] - FEVER_TOLERANCE,
            "c_flag_f1_not_lower": r["ragtruth_flag"]["f1"] >= base["ragtruth_flag"]["f1"],
            "d_latency_within_limit": r["model_ms_mean"] <= SLOWDOWN_LIMIT * base["model_ms_mean"],
        }
        r["passes"] = all(r["gates"].values())

    passing = [r for r in results[1:] if r["passes"]]
    winner: dict[str, Any] | None = None
    if passing:
        top = max(r["mean_macro_f1"] for r in passing)
        # Rule 4: CANDIDATES order is "changes less" first.
        winner = next(r for r in passing if r["mean_macro_f1"] >= top - SIMPLER_WITHIN)

    escalation: list[dict[str, Any]] = []
    escalate_below = None
    if winner is not None:
        name = winner["name"]
        e = np.concatenate([scores[name][d][0] for d in DATASETS])
        c = np.concatenate([scores[name][d][1] for d in DATASETS])
        t_s, t_c = winner["support_threshold"], winner["contradict_threshold"]
        conf = confidences(e, c, t_s, t_c)
        for t in ESCALATION_GRID:
            escalation.append({"escalate_below": t, "share_escalated": float((conf < t).mean())})
        allowed = [r for r in escalation if r["share_escalated"] <= MAX_ESCALATION]
        escalate_below = max(r["escalate_below"] for r in allowed) if allowed else None

    today = dt.date.today().isoformat()
    out = RESULTS_DIR / f"{today}_tuning_evidence_dev{'_' + args.tag if args.tag else ''}"
    record = {
        "kind": "tuning",
        "dataset": "evidence_tuning",  # results_table.py skips this folder
        "verifier": DEFAULT_NLI,
        "split": "dev",
        "date": today,
        "command": command_line(),
        "groundcheck_version": __version__,
        "git": git,
        "hardware": hardware(),
        "manifests": {
            d: {
                "path": str(manifest_path(SPLITS_DIR, d, "dev").relative_to(REPO)),
                "sha256": sha256_of(manifest_path(SPLITS_DIR, d, "dev")),
            }
            for d in DATASETS
        },
        "model": model.name,
        "selection": {"ranker": DEFAULT_RANKER, "top_k": 5},
        "rule": {
            "fever_tolerance": FEVER_TOLERANCE,
            "slowdown_limit": SLOWDOWN_LIMIT,
            "simpler_within": SIMPLER_WITHIN,
            "bootstrap": {"resamples": RESAMPLES, "seed": 0, "unit": "group"},
        },
        "candidates": results,
        "winner": winner["name"] if winner else None,
        "escalation": escalation,
        "escalate_below": escalate_below,
    }
    write_json(out / "run.json", record)
    (out / "summary.md").write_text(summary(record))
    config_out = {
        "command": command_line(),
        "date": today,
        "run": str(out.relative_to(REPO)),
        "tuned_on": [f"{d}/dev" for d in DATASETS],
        "verifier": DEFAULT_NLI,
        "winner": record["winner"],
        "default": (
            {
                "model": model.name,
                "mode": winner["mode"],
                "skip_wordless": winner["skip_wordless"],
                "support_threshold": winner["support_threshold"],
                "contradict_threshold": winner["contradict_threshold"],
                "escalate_below": escalate_below,
            }
            if winner
            else None
        ),
    }
    write_json(CONFIGS_DIR / "evidence.json", config_out)
    print(f"winner: {record['winner']}; wrote {out}")


def summary(record: dict[str, Any]) -> str:
    lines = [
        "# How the default verifier reads evidence (M8, dev only)",
        "",
        f"Model {record['model']}, {record['selection']['ranker']}, top "
        f"{record['selection']['top_k']}. Commit `{record['git']['commit'][:7]}`, "
        f"dirty {record['git']['dirty']}. The rule is in eval/tune_evidence.py's docstring.",
        "",
        "| Candidate | Thresholds (support, contradict) | FEVER dev F1 | RAGTruth dev F1 | "
        "Mean | RAGTruth flag P / R / F1 | RAGTruth F1 vs baseline [95% CI] | "
        "Model ms mean / p95 | Passes |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in record["candidates"]:
        f = r["ragtruth_flag"]
        d = r.get("ragtruth_macro_f1_vs_baseline")
        vs = f"{d['value']:+.3f} [{d['ci_low']:+.3f}, {d['ci_high']:+.3f}]" if d else "–"
        passes = "–" if "passes" not in r else ("yes" if r["passes"] else "no")
        lines.append(
            f"| {r['name']} | {r['support_threshold']}, {r['contradict_threshold']} | "
            f"{r['macro_f1']['fever']:.3f} | {r['macro_f1']['ragtruth']:.3f} | "
            f"{r['mean_macro_f1']:.3f} | {f['precision']:.3f} / {f['recall']:.3f} / "
            f"{f['f1']:.3f} | {vs} | {r['model_ms_mean']:.0f} / {r['model_ms_p95']:.0f} | "
            f"{passes} |"
        )
    lines += ["", "Gates per candidate (rule 3):", ""]
    for r in record["candidates"][1:]:
        failed = [k for k, ok in r["gates"].items() if not ok]
        lines.append(
            f"- {r['name']}: " + ("all passed" if not failed else "failed " + ", ".join(failed))
        )
    lines += [
        "",
        f"**Winner:** {record['winner'] or 'none (default unchanged)'}",
        "",
    ]
    if record["escalate_below"] is not None:
        lines.append(f"Cascade escalation threshold for the winner: {record['escalate_below']}")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    main()
