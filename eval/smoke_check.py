"""CI smoke test: does today's code still reproduce a saved evaluation run?

    uv run python eval/smoke_check.py                     # default: RAGTruth dev, 40 claims
    uv run python eval/smoke_check.py --run eval/results/2026-12-15_fever_dev_nli-xsmall --n 20

Desk analogy: once a week the editor-in-chief hands the fact-checker a few
old drafts whose verdicts are already on file. If the answers come back
different, something changed in the desk's routine, and nobody should
publish the old scorecard as if it still described the desk.

It downloads only the raw files the run's dataset needs (checksum-pinned),
re-runs the run's own verifier on the first N examples of its manifest, and
compares example by example with the saved predictions.jsonl:
- labels must agree on at least --min-agreement of the examples (default
  0.95; models give slightly different floats on different CPUs, and a claim
  sitting on a threshold can flip);
- the median confidence difference must stay below 0.01.
It exits 1 and prints every disagreement otherwise. Dev runs only: CI must
never read the test split.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

from common import RAW_DIR, REPO, SPLITS_DIR

from groundcheck.config import get_settings
from groundcheck.evaluation.datasets import load_split
from groundcheck.evaluation.runner import predict
from groundcheck.evaluation.sources import RAW_FILES, download
from groundcheck.evaluation.splits import read_jsonl
from groundcheck.verifiers.factory import make_verifier

DEFAULT_RUN = REPO / "eval" / "results" / "2026-12-15_ragtruth_dev_nli-xsmall"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--n", type=int, default=40)
    parser.add_argument("--min-agreement", type=float, default=0.95)
    args = parser.parse_args()

    run = json.loads((args.run / "run.json").read_text())
    if run["split"] != "dev":
        sys.exit("smoke checks use dev runs only; the test split stays sealed")
    for key, spec in RAW_FILES.items():
        if key.startswith(f"{run['dataset']}/") and spec.group == "core":
            download(key, RAW_DIR)
    examples = load_split(run["dataset"], "dev", SPLITS_DIR, RAW_DIR)[: args.n]
    saved = {p["id"]: p for p in read_jsonl(args.run / "predictions.jsonl")}
    verifier = make_verifier(run["verifier"]["name"], get_settings())
    fresh = predict(examples, verifier)

    agree, gaps, problems = 0, [], []
    for p in fresh:
        old = saved[p.id]
        gaps.append(abs(p.confidence - old["confidence"]))
        if p.pred.value == old["pred"]:
            agree += 1
        else:
            problems.append(
                f"  {p.id}: saved {old['pred']} ({old['confidence']:.4f}), "
                f"now {p.pred.value} ({p.confidence:.4f})"
            )
    share = agree / len(fresh)
    median_gap = statistics.median(gaps)
    print(
        f"{run['dataset']} dev, {run['verifier']['name']}, first {len(fresh)} examples: "
        f"labels agree on {agree}/{len(fresh)} ({share:.1%}); "
        f"median confidence difference {median_gap:.5f}"
    )
    print("\n".join(problems))
    if share < args.min_agreement or median_gap >= 0.01:
        sys.exit("smoke check FAILED: the code no longer reproduces the saved run")
    print("smoke check passed")


if __name__ == "__main__":
    main()
