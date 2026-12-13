"""Score a claim extractor on the hand-labelled extraction set and record the run.

    uv run python eval/run_extraction_eval.py --extractor rule_based --split dev
    uv run python eval/run_extraction_eval.py --extractor rule_based --split test --confirm-test
    uv run python eval/run_extraction_eval.py --extractor llm --split dev --max-cost-usd 0.05

The llm extractor needs GROUNDCHECK_LLM_API_KEY and demo mode off, and it
spends real money: --max-cost-usd stops the run once that much is spent.
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from common import REPO, RESULTS_DIR, command_line

from groundcheck import __version__
from groundcheck.claims.base import ClaimExtractor, ExtractionResult
from groundcheck.claims.llm_extractor import LLMClaimExtractor
from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.config import get_settings
from groundcheck.evaluation.extraction import score_extraction
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import sha256_of
from groundcheck.evaluation.splits import write_json, write_jsonl

GOLD = REPO / "eval" / "extraction" / "gold.jsonl"


def make_extractor(name: str) -> tuple[ClaimExtractor, dict[str, Any]]:
    """The extractor plus the settings that describe it in the run record."""
    if name == "rule_based":
        return RuleBasedExtractor(), {}
    settings = get_settings()
    if not settings.llm_enabled or settings.llm_api_key is None:
        sys.exit("the llm extractor needs GROUNDCHECK_LLM_API_KEY and GROUNDCHECK_DEMO_MODE=false")
    from groundcheck.llm.anthropic_client import AnthropicClient

    client = AnthropicClient(settings.llm_api_key.get_secret_value(), model=settings.llm_model)
    return LLMClaimExtractor(client), {"model": client.model, "effort": client.effort}


def _summary(run: dict[str, Any]) -> str:
    m = run["metrics"]

    def fmt(key: str) -> str:
        i = m[key]
        return f"{i['value']:.3f} [{i['ci_low']:.3f}, {i['ci_high']:.3f}]"

    ex = run["extractor"]
    return "\n".join(
        [
            f"# extraction / {run['split']} / {ex['name']} v{ex['version']}",
            "",
            f"Date: {run['date']} · {m['n_answers']} answers · {m['n_gold_claims']} gold claims · "
            f"{m['n_predicted_claims']} predicted claims · commit `{run['git']['commit'][:7]}`"
            f"{' (dirty)' if run['git']['dirty'] else ''}",
            "",
            f"Command: `{run['command']}`",
            "",
            "| Metric | Value [95% CI] |",
            "|---|---|",
            f"| Claim recall (gold claims covered) | {fmt('claim_recall')} |",
            f"| Claim precision (predictions covering a gold claim) | {fmt('claim_precision')} |",
            f"| Gold claims per matched prediction (1 = atomic) | "
            f"{fmt('gold_claims_per_matched_prediction')} |",
            f"| Check-worthy sentence precision | {fmt('checkworthy_precision')} |",
            f"| Check-worthy sentence recall | {fmt('checkworthy_recall')} |",
            "",
            f"Cost: ${run['cost_usd']:.4f} · fallbacks: {run['fallbacks']} · "
            f"wall time: {run['wall_seconds']:.2f} s",
            "",
            f"Hardware: {run['hardware']['cpu']}, {run['hardware']['logical_cpus']} logical CPUs",
            "",
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extractor", choices=("rule_based", "llm"), required=True)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--confirm-test", action="store_true")
    parser.add_argument("--max-cost-usd", type=float, default=0.05)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    if args.split == "test" and not args.confirm_test:
        sys.exit("refusing to run on the test split without --confirm-test")

    gold = [json.loads(line) for line in GOLD.read_text().splitlines()]
    gold = [g for g in gold if g["split"] == args.split]
    extractor, extra_params = make_extractor(args.extractor)

    started = dt.datetime.now(dt.UTC)
    results: list[ExtractionResult] = []
    spent = 0.0
    for g in gold:
        if spent >= args.max_cost_usd:
            sys.exit(
                f"budget cap reached after {len(results)} answers (${spent:.4f}); no run saved"
            )
        result = extractor.extract(g["answer"])
        spent += result.cost_usd
        results.append(result)
    wall_seconds = (dt.datetime.now(dt.UTC) - started).total_seconds()

    run = {
        "date": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "extraction",
        "split": args.split,
        "gold": {"path": str(GOLD.relative_to(REPO)), "sha256": sha256_of(GOLD)},
        "extractor": {"name": extractor.name, "version": extractor.version, **extra_params},
        "groundcheck_version": __version__,
        "git": git_state(),
        "command": command_line(),
        "hardware": hardware(),
        "wall_seconds": wall_seconds,
        "cost_usd": spent,
        "fallbacks": sum(r.fallback_reason is not None for r in results),
        "metrics": score_extraction(gold, [r.claims for r in results]),
    }
    name = f"{started:%Y-%m-%d}_extraction_{args.split}_{extractor.name}"
    out = args.results_dir / name
    if out.exists():
        out = args.results_dir / f"{name}_{started:%H%M%S}"
    write_json(out / "run.json", run)
    write_jsonl(
        out / "predictions.jsonl",
        (
            {
                "answer_id": g["answer_id"],
                "extractor": r.extractor,
                "fallback_reason": r.fallback_reason,
                "invalid_items": r.invalid_items,
                "claims": [c.model_dump(mode="json") for c in r.claims],
            }
            for g, r in zip(gold, results, strict=True)
        ),
    )
    (out / "summary.md").write_text(_summary(run))
    print((out / "summary.md").read_text())
    print(f"results written to {out}")


if __name__ == "__main__":
    main()
