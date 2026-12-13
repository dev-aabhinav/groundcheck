"""Evaluate one verifier on one dataset split and record the run.

    uv run python eval/run_eval.py --dataset fever --split dev --verifier word_overlap
    uv run python eval/run_eval.py --dataset fever --split test --verifier word_overlap \
        --confirm-test

Running on the test split requires --confirm-test: a deliberate speed bump,
because test results must only be looked at once a method is final.
"""

import argparse
import json
import sys
from pathlib import Path

from common import CONFIGS_DIR, RAW_DIR, RESULTS_DIR, SPLITS_DIR, command_line

from groundcheck.evaluation.datasets import DATASETS, SPLITS, load_split, manifest_path
from groundcheck.evaluation.runner import record_run
from groundcheck.evaluation.sources import sha256_of
from groundcheck.verifiers.base import Verifier
from groundcheck.verifiers.majority import MajorityVerifier
from groundcheck.verifiers.word_overlap import WordOverlapVerifier

VERIFIERS = ("majority", "word_overlap")


def make_verifier(name: str) -> Verifier:
    config_path = CONFIGS_DIR / f"{name}.json"
    params = json.loads(config_path.read_text())["params"] if config_path.exists() else {}
    if name == "majority":
        return MajorityVerifier()
    if name == "word_overlap":
        return WordOverlapVerifier(**params)
    raise ValueError(f"unknown verifier {name!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASETS, required=True)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--verifier", choices=VERIFIERS, required=True)
    parser.add_argument("--confirm-test", action="store_true")
    parser.add_argument("--limit", type=int, help="first N examples only (smoke tests)")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--resamples", type=int, default=1000)
    args = parser.parse_args()

    if args.split == "test" and not args.confirm_test:
        sys.exit("refusing to run on the test split without --confirm-test")
    examples = load_split(args.dataset, args.split, SPLITS_DIR, RAW_DIR)
    if args.limit:
        examples = examples[: args.limit]
    manifest = manifest_path(SPLITS_DIR, args.dataset, args.split)
    out = record_run(
        examples=examples,
        verifier=make_verifier(args.verifier),
        dataset=args.dataset,
        split=args.split,
        manifest=manifest.relative_to(SPLITS_DIR.parent.parent),
        manifest_sha256=sha256_of(manifest),
        command=command_line(),
        results_dir=args.results_dir,
        n_resamples=args.resamples,
    )
    print((out / "summary.md").read_text())
    print(f"results written to {out}")


if __name__ == "__main__":
    main()
