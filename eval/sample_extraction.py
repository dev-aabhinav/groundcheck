"""Draw the answers for the hand-labelled claim-extraction set.

    uv run python eval/sample_extraction.py          # write candidates.jsonl
    uv run python eval/sample_extraction.py --check  # gold.jsonl still matches?

The first form writes the sampled answers with their sentence spans and
empty claim lists (git-ignored); a person then writes the gold claims into
eval/extraction/gold.jsonl. The second form re-draws the sample and confirms
gold.jsonl holds exactly those answers, splits and sentence spans, so nobody
can quietly swap an answer in or out.

Why these answers: they come from RAGTruth's upstream *train* split (the
same pool as our ragtruth_dev manifest) but never from an answer already in
that manifest, so extraction labels cannot leak into verifier evaluation.
Stratified by task so QA, summaries and data-to-text are all represented.
"""

import argparse
import json
import random
import sys
from typing import Any

from common import RAW_DIR, REPO, SEED, SPLITS_DIR

from groundcheck.claims.base import sentence_units
from groundcheck.evaluation.datasets.ragtruth import _load_raw
from groundcheck.evaluation.splits import sample_per_stratum

PER_TASK = {"dev": 2, "test": 4}  # 6 answers per task, 18 in total
EXTRACTION_DIR = REPO / "eval" / "extraction"


def sample_answers() -> list[dict[str, Any]]:
    responses, sources = _load_raw(RAW_DIR)
    used = {
        json.loads(line)["response_id"]
        for line in (SPLITS_DIR / "ragtruth_dev.jsonl").read_text().splitlines()
    }
    pool = [
        r
        for r in responses
        if r["split"] == "train" and r["quality"] == "good" and r["id"] not in used
    ]
    task = {r["id"]: sources[r["source_id"]]["task_type"] for r in pool}
    per_task = sum(PER_TASK.values())
    chosen = sample_per_stratum(
        pool,
        lambda r: task[r["id"]],
        lambda r: r["id"],
        dict.fromkeys(set(task.values()), per_task),
        SEED,
    )
    # Within each task, a seeded shuffle decides which answers are dev.
    rng = random.Random(SEED)
    rows: list[dict[str, Any]] = []
    for t in sorted(set(task.values())):
        ids = sorted(r["id"] for r in chosen if task[r["id"]] == t)
        dev = set(rng.sample(ids, PER_TASK["dev"]))
        for r in chosen:
            if r["id"] not in ids:
                continue
            text = r["response"]
            rows.append(
                {
                    "answer_id": r["id"],
                    "task": t,
                    "split": "dev" if r["id"] in dev else "test",
                    "answer": text,
                    "sentences": [
                        {"start": u.span.start, "end": u.span.end, "claims": []}
                        for u in sentence_units(text)
                    ],
                }
            )
    return rows


def _shape(row: dict[str, Any]) -> tuple[Any, ...]:
    """Everything about an answer except its gold claims."""
    spans = tuple((s["start"], s["end"]) for s in row["sentences"])
    return (row["answer_id"], row["task"], row["split"], row["answer"], spans)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = sample_answers()
    if args.check:
        gold = [
            json.loads(line) for line in (EXTRACTION_DIR / "gold.jsonl").read_text().splitlines()
        ]
        if sorted(map(_shape, gold)) != sorted(map(_shape, rows)):
            sys.exit("gold.jsonl does not match the seeded sample")
        print(f"gold.jsonl matches the seeded sample ({len(rows)} answers)")
        return
    out = EXTRACTION_DIR / "candidates.jsonl"
    out.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))
    print(f"wrote {len(rows)} answers to {out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
