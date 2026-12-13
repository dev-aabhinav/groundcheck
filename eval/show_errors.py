"""Print real misclassified examples from a results folder, for error analysis.

    uv run python eval/show_errors.py eval/results/2026-12-13_fever_dev_word_overlap --n 3

Groups errors by (gold label -> predicted label) and shows a few of each with
the claim and the start of its evidence. Use it on DEV runs: studying test
errors and then changing the method would leak the test set into development.
"""

import argparse
import json
import random
from pathlib import Path

from common import RAW_DIR, SPLITS_DIR

from groundcheck.evaluation.datasets import load_split
from groundcheck.evaluation.splits import read_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--n", type=int, default=3, help="examples per error type")
    parser.add_argument("--evidence-chars", type=int, default=300)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    run = json.loads((args.run_dir / "run.json").read_text())
    if run["split"] == "test":
        print("WARNING: these are TEST errors. Do not tune anything based on them.\n")
    examples = {e.id: e for e in load_split(run["dataset"], run["split"], SPLITS_DIR, RAW_DIR)}
    errors: dict[tuple[str, str], list[dict[str, object]]] = {}
    for p in read_jsonl(args.run_dir / "predictions.jsonl"):
        if p["gold"] != p["pred"]:
            errors.setdefault((p["gold"], p["pred"]), []).append(p)

    rng = random.Random(args.seed)  # reproducible choice of examples
    for (gold, pred), items in sorted(errors.items(), key=lambda kv: -len(kv[1])):
        print(f"## gold {gold} -> predicted {pred} ({len(items)} errors)\n")
        for p in rng.sample(items, min(args.n, len(items))):
            ex = examples[str(p["id"])]
            evidence = " | ".join(ex.evidence)[: args.evidence_chars].replace("\n", " ")
            print(f"- id {ex.id} (confidence {p['confidence']:.2f})")
            print(f"  claim:    {ex.claim}")
            print(f"  evidence: {evidence}...\n")


if __name__ == "__main__":
    main()
