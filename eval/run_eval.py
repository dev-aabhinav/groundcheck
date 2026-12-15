"""Evaluate one verifier on one dataset split and record the run.

    uv run python eval/run_eval.py --dataset fever --split dev --verifier word_overlap
    uv run python eval/run_eval.py --dataset fever --split test --verifier word_overlap \
        --confirm-test

Running on the test split requires --confirm-test: a deliberate speed bump,
because test results must only be looked at once a method is final.

llm_judge and cascade make paid API calls: they need an API key, demo mode
off, and --max-cost-usd; if the cap is reached, no run is saved.
"""

import argparse
import shutil
import sys
from pathlib import Path

from common import RAW_DIR, RESULTS_DIR, SPLITS_DIR, command_line

from groundcheck.config import get_settings
from groundcheck.evaluation.datasets import DATASETS, SPLITS, load_split, manifest_path
from groundcheck.evaluation.runner import record_run
from groundcheck.evaluation.sources import sha256_of
from groundcheck.llm.budget import BudgetedClient
from groundcheck.verifiers.factory import LLM_VERIFIERS, VERIFIERS, make_llm_client, make_verifier


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=DATASETS, required=True)
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--verifier", choices=VERIFIERS, required=True)
    parser.add_argument("--confirm-test", action="store_true")
    parser.add_argument("--limit", type=int, help="first N examples only (smoke tests)")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--resamples", type=int, default=1000)
    parser.add_argument("--max-cost-usd", type=float, help="required for paid verifiers")
    args = parser.parse_args()

    if args.split == "test" and not args.confirm_test:
        sys.exit("refusing to run on the test split without --confirm-test")
    examples = load_split(args.dataset, args.split, SPLITS_DIR, RAW_DIR)
    if args.limit:
        examples = examples[: args.limit]
    manifest = manifest_path(SPLITS_DIR, args.dataset, args.split)
    settings = get_settings()
    budget = None
    if args.verifier in LLM_VERIFIERS:
        if args.max_cost_usd is None:
            sys.exit(f"{args.verifier} makes paid calls: pass --max-cost-usd")
        budget = BudgetedClient(make_llm_client(settings), args.max_cost_usd)
    verifier = make_verifier(args.verifier, settings, llm=budget)
    out = record_run(
        examples=examples,
        verifier=verifier,
        dataset=args.dataset,
        split=args.split,
        manifest=manifest.relative_to(SPLITS_DIR.parent.parent),
        manifest_sha256=sha256_of(manifest),
        command=command_line(),
        results_dir=args.results_dir,
        n_resamples=args.resamples,
    )
    if budget is not None and budget.exhausted:
        # Later claims fell back instead of being judged: the run is not valid.
        shutil.rmtree(out)
        sys.exit(f"budget cap reached (${budget.spent:.4f}); no run saved")
    print((out / "summary.md").read_text())
    print(f"results written to {out}")


if __name__ == "__main__":
    main()
