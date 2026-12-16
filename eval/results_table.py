"""Print a Markdown table of all recorded runs, read straight from run.json files.

    uv run python eval/results_table.py              # all verifier runs
    uv run python eval/results_table.py --split test
    uv run python eval/results_table.py --kind extraction
    uv run python eval/results_table.py --kind retrieval --split test

Tables in README.md and docs/EVALUATION.md are pasted from this output, so no
number is ever typed by hand.
"""

import argparse
import json

from common import RESULTS_DIR


def fmt(interval: dict[str, float]) -> str:
    return f"{interval['value']:.3f} [{interval['ci_low']:.3f}, {interval['ci_high']:.3f}]"


def extraction_table(split: str | None) -> None:
    print(
        "| Split | Extractor | Answers | Gold claims | Predicted claims | Claim recall "
        "| Claim precision | Gold claims per matched prediction | Check-worthy precision "
        "| Check-worthy recall | Cost | Run |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for path in sorted(RESULTS_DIR.glob("*/run.json")):
        run = json.loads(path.read_text())
        if run["dataset"] != "extraction" or (split and run["split"] != split):
            continue
        m = run["metrics"]
        print(
            f"| {run['split']} | {run['extractor']['name']} | {m['n_answers']} "
            f"| {m['n_gold_claims']} | {m['n_predicted_claims']} | {fmt(m['claim_recall'])} "
            f"| {fmt(m['claim_precision'])} | {fmt(m['gold_claims_per_matched_prediction'])} "
            f"| {fmt(m['checkworthy_precision'])} | {fmt(m['checkworthy_recall'])} "
            f"| ${run['cost_usd']:.4f} "
            f"| [{path.parent.name}](eval/results/{path.parent.name}/summary.md) |"
        )


def retrieval_table(split: str | None) -> None:
    print(
        "| Split | Ranker | Queries | Hit@1 | Hit@5 | Hit@10 | Evidence recall@5 | MRR@10 "
        "| Latency/request (mean, p95) | Run |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|")
    for path in sorted(RESULTS_DIR.glob("*/run.json")):
        run = json.loads(path.read_text())
        if run["dataset"] != "fever_retrieval" or (split and run["split"] != split):
            continue
        m = run["metrics"]
        lat = m["latency_ms_per_request"]
        print(
            f"| {run['split']} | {run['ranker']['name']} | {m['n_queries']} "
            f"| {fmt(m['hit@1'])} | {fmt(m['hit@5'])} | {fmt(m['hit@10'])} "
            f"| {fmt(m['evidence_recall@5'])} | {fmt(m['mrr@10'])} "
            f"| {lat['mean']:.0f} / {lat['p95']:.0f} ms "
            f"| [{path.parent.name}](eval/results/{path.parent.name}/summary.md) |"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"))
    parser.add_argument(
        "--kind", choices=("verification", "extraction", "retrieval"), default="verification"
    )
    args = parser.parse_args()
    if args.kind == "extraction":
        extraction_table(args.split)
        return
    if args.kind == "retrieval":
        retrieval_table(args.split)
        return

    print(
        "| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy "
        "| ECE | Latency/claim (mean) | Cost/1k claims | Run |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for path in sorted(RESULTS_DIR.glob("*/run.json")):
        run = json.loads(path.read_text())
        if run["dataset"] in (
            "extraction",
            "fever_retrieval",
            "nli_tuning",
            "attribution_bench",
            "citation_tuning",
            "credibility",
        ) or (args.split and run["split"] != args.split):
            continue
        m = run["metrics"]
        flag = m["flag_not_supported"]
        print(
            f"| {run['dataset']} | {run['split']} | {run['verifier']['name']} "
            f"| {m['n_examples']} | {fmt(m['macro_f1'])} | {fmt(flag['precision'])} "
            f"| {fmt(flag['recall'])} | {fmt(m['accuracy'])} | {fmt(m['ece'])} "
            f"| {m['latency_ms_per_claim']['mean']:.2f} ms "
            f"| ${m['cost_usd_per_1000_claims']:.2f} "
            f"| [{path.parent.name}](eval/results/{path.parent.name}/summary.md) |"
        )


if __name__ == "__main__":
    main()
