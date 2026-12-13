"""Paired comparison of two runs on the same examples: is the difference real?

    uv run python eval/compare_runs.py RUN_A RUN_B --metric hit@5

Both runs must have per-example values of the metric in predictions.jsonl
(retrieval runs do). The bootstrap resamples *groups* and takes the
difference A - B on the same resampled examples, so the noise both runs share
(easy or hard queries) cancels out. That makes it much more sensitive than
comparing two separate confidence intervals.

Rule used for decisions (ADR 0026): if the 95% interval of the difference
includes 0, the two runs are treated as tied on that metric.
"""

import argparse
import json
from pathlib import Path

import numpy as np

from groundcheck.evaluation.bootstrap import IndexArray, bootstrap


def load(run: Path, metric: str) -> dict[str, tuple[str, float]]:
    rows = [json.loads(line) for line in (run / "predictions.jsonl").read_text().splitlines()]
    return {r["id"]: (r["group"], float(r[metric])) for r in rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_a", type=Path)
    parser.add_argument("run_b", type=Path)
    parser.add_argument("--metric", default="hit@5")
    args = parser.parse_args()

    a, b = load(args.run_a, args.metric), load(args.run_b, args.metric)
    if a.keys() != b.keys():
        raise SystemExit("the two runs did not score the same examples")
    ids = sorted(a)
    diff = np.array([a[i][1] - b[i][1] for i in ids])

    def mean_diff(idx: IndexArray) -> dict[str, float]:
        return {"diff": float(diff[idx].mean())}

    interval = bootstrap(mean_diff, [a[i][0] for i in ids])["diff"]
    tied = interval.low <= 0.0 <= interval.high
    print(
        f"{args.metric}: A = {np.mean([a[i][1] for i in ids]):.3f}, "
        f"B = {np.mean([b[i][1] for i in ids]):.3f}"
    )
    print(f"A - B = {interval.value:+.4f} [95% CI {interval.low:+.4f}, {interval.high:+.4f}]")
    print(f"A better on {int((diff > 0).sum())} examples, B better on {int((diff < 0).sum())}")
    print("tied (interval includes 0)" if tied else "difference is significant at 95%")


if __name__ == "__main__":
    main()
