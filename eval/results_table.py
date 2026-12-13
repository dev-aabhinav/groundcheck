"""Print a Markdown table of all recorded runs, read straight from run.json files.

    uv run python eval/results_table.py              # all runs
    uv run python eval/results_table.py --split test

Tables in README.md and docs/EVALUATION.md are pasted from this output, so no
number is ever typed by hand.
"""

import argparse
import json

from common import RESULTS_DIR


def fmt(interval: dict[str, float]) -> str:
    return f"{interval['value']:.3f} [{interval['ci_low']:.3f}, {interval['ci_high']:.3f}]"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"))
    args = parser.parse_args()

    print(
        "| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy "
        "| ECE | Latency/claim (mean) | Cost/1k claims | Run |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for path in sorted(RESULTS_DIR.glob("*/run.json")):
        run = json.loads(path.read_text())
        if args.split and run["split"] != args.split:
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
