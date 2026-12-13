"""Choose the word-overlap baseline's threshold on the DEV splits only.

    uv run python eval/tune_word_overlap.py

Tries thresholds 0.05, 0.10, ..., 0.95 and keeps the one with the best mean
macro-F1 across FEVER dev and RAGTruth dev. Writes eval/configs/word_overlap.json,
which run_eval.py reads. The test split is never touched here.
"""

import datetime as dt

import numpy as np
from common import CONFIGS_DIR, RAW_DIR, SPLITS_DIR, command_line

from groundcheck.evaluation import metrics as m
from groundcheck.evaluation.datasets import load_split
from groundcheck.evaluation.splits import write_json
from groundcheck.schemas import Label
from groundcheck.verifiers.word_overlap import WordOverlapVerifier

GRID = [round(0.05 * i, 2) for i in range(1, 20)]


def main() -> None:
    verifier = WordOverlapVerifier()
    # Overlap scores do not depend on the threshold, so compute them once.
    scored = {}
    for dataset in ("fever", "ragtruth"):
        examples = load_split(dataset, "dev", SPLITS_DIR, RAW_DIR)
        scores = np.array([verifier.overlap(ex.claim, ex.evidence)[0] for ex in examples])
        scored[dataset] = (m.encode([ex.label for ex in examples]), scores)

    supported, nei = m.encode([Label.SUPPORTED])[0], m.encode([Label.NOT_ENOUGH_INFO])[0]
    grid = []
    for threshold in GRID:
        row: dict[str, float] = {"threshold": threshold}
        for dataset, (gold, scores) in scored.items():
            pred = np.where(scores >= threshold, supported, nei)
            row[dataset] = m.macro_f1(gold, pred)
        row["mean"] = (row["fever"] + row["ragtruth"]) / 2
        grid.append(row)
    best = max(grid, key=lambda r: r["mean"])
    print("threshold  fever  ragtruth  mean")
    for r in grid:
        mark = "  <- chosen" if r is best else ""
        print(
            f"{r['threshold']:9.2f}  {r['fever']:.3f}  {r['ragtruth']:.3f}  {r['mean']:.3f}{mark}"
        )
    write_json(
        CONFIGS_DIR / "word_overlap.json",
        {
            "verifier": "word_overlap",
            "params": {"threshold": best["threshold"]},
            "tuned_on": ["fever/dev", "ragtruth/dev"],
            "objective": "mean macro-F1 across the two dev splits",
            "date": dt.date.today().isoformat(),
            "command": command_line(),
            "grid": grid,
        },
    )


if __name__ == "__main__":
    main()
