"""Paired comparison of two runs on the same examples: is the difference real?

    uv run python eval/compare_runs.py RUN_A RUN_B --metric hit@5
    uv run python eval/compare_runs.py RUN_A RUN_B --metric macro_f1

Two kinds of metric:
- per-example values stored in predictions.jsonl (retrieval runs: hit@5,
  reciprocal_rank, ...): the mean of A - B;
- label metrics computed from the gold and pred columns of verifier runs
  (macro_f1, accuracy, flag_f1, flag_precision, flag_recall): the metric of A
  minus the metric of B on the same examples.

The bootstrap resamples *groups* and takes the difference A - B on the same
resampled examples, so the noise both runs share (easy or hard queries)
cancels out. That makes it much more sensitive than comparing two separate
confidence intervals.

Rule used for decisions (ADR 0026): if the 95% interval of the difference
includes 0, the two runs are treated as tied on that metric.
"""

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from groundcheck.evaluation import metrics as m
from groundcheck.evaluation.bootstrap import IndexArray, bootstrap
from groundcheck.schemas import Label

LabelMetric = Callable[[np.ndarray, np.ndarray], float]
LABEL_METRICS: dict[str, LabelMetric] = {
    "macro_f1": m.macro_f1,
    "accuracy": m.accuracy,
    "flag_f1": lambda g, p: m.flag_scores(g, p)["f1"],
    "flag_precision": lambda g, p: m.flag_scores(g, p)["precision"],
    "flag_recall": lambda g, p: m.flag_scores(g, p)["recall"],
}


def rows_of(run: Path) -> dict[str, dict[str, Any]]:
    rows = [json.loads(line) for line in (run / "predictions.jsonl").read_text().splitlines()]
    return {r["id"]: r for r in rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_a", type=Path)
    parser.add_argument("run_b", type=Path)
    parser.add_argument("--metric", default="hit@5")
    args = parser.parse_args()

    a, b = rows_of(args.run_a), rows_of(args.run_b)
    if a.keys() != b.keys():
        raise SystemExit("the two runs did not score the same examples")
    ids = sorted(a)
    groups = [a[i]["group"] for i in ids]

    if args.metric in LABEL_METRICS:
        fn = LABEL_METRICS[args.metric]
        gold = m.encode([Label(a[i]["gold"]) for i in ids])
        pred_a = m.encode([Label(a[i]["pred"]) for i in ids])
        pred_b = m.encode([Label(b[i]["pred"]) for i in ids])

        def diff(idx: IndexArray) -> dict[str, float]:
            return {"diff": fn(gold[idx], pred_a[idx]) - fn(gold[idx], pred_b[idx])}

        value_a, value_b = fn(gold, pred_a), fn(gold, pred_b)
        right_a, right_b = pred_a == gold, pred_b == gold
        better_a, better_b = int((right_a & ~right_b).sum()), int((right_b & ~right_a).sum())
    else:
        per = np.array([a[i][args.metric] - b[i][args.metric] for i in ids], dtype=float)

        def diff(idx: IndexArray) -> dict[str, float]:
            return {"diff": float(per[idx].mean())}

        value_a = float(np.mean([a[i][args.metric] for i in ids]))
        value_b = float(np.mean([b[i][args.metric] for i in ids]))
        better_a, better_b = int((per > 0).sum()), int((per < 0).sum())

    interval = bootstrap(diff, groups)["diff"]
    tied = interval.low <= 0.0 <= interval.high
    print(f"{args.metric}: A = {value_a:.3f}, B = {value_b:.3f}")
    print(f"A - B = {interval.value:+.4f} [95% CI {interval.low:+.4f}, {interval.high:+.4f}]")
    print(f"A better on {better_a} examples, B better on {better_b}")
    print("tied (interval includes 0)" if tied else "difference is significant at 95%")


if __name__ == "__main__":
    main()
