"""AttributionBench: does the evidence a generative search answer cites
actually support the claim it is cited for? (M5 citation check)

Each row is one claim from a real AI search or long-form QA answer, the text
of the source(s) it cites, and a human label: "attributable" (the cited text
supports the claim) or "not attributable". The rows come from seven earlier
human-annotated datasets (ExpertQA, Stanford-GenSearch, AttributedQA, LFQA in
the in-distribution splits; HAGRID, BEGIN, AttrScore in the out-of-distribution
test split), balanced to 50% of each label within every source dataset.

We use the published files as they are, pinned by revision and checksum, so no
manifest is built: dev for tuning, test once, test_ood once as an extra check.
Labels map onto ours as: attributable -> supported, not attributable -> not
enough info (the benchmark does not separate "contradicts" from "does not say").
"""

import json
from pathlib import Path

from groundcheck.evaluation.sources import raw_path
from groundcheck.evaluation.types import EvalExample
from groundcheck.schemas import Label

SPLITS = ("dev", "test", "test_ood")
LABELS = {"attributable": Label.SUPPORTED, "not attributable": Label.NOT_ENOUGH_INFO}


def raw_key(split: str) -> str:
    if split not in SPLITS:
        raise ValueError(f"unknown split {split!r}; choose from {SPLITS}")
    return f"attribution_bench/{split}.jsonl"


def load(split: str, raw_dir: Path) -> list[EvalExample]:
    examples = []
    for line in raw_path(raw_key(split), raw_dir).read_text().splitlines():
        row = json.loads(line)
        evidence = tuple(text for text in row["references"] if text.strip())
        examples.append(
            EvalExample(
                id=row["id"],
                dataset="attribution_bench",
                claim=row["claim"],
                evidence=evidence,
                label=LABELS[row["attribution_label"]],
                # Claims about the same question usually come from one answer and
                # share sources, so they are resampled together.
                group=f"{row['src_dataset']}::{row['question']}",
                subset=row["src_dataset"],
            )
        )
    return examples
