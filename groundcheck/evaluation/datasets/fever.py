"""FEVER claims with their gold evidence sentences (copenlu/fever_gold_evidence).

FEVER (Thorne et al., 2018): crowd workers wrote claims about Wikipedia and
labelled each SUPPORTS / REFUTES / NOT ENOUGH INFO with the evidence
sentences. For NOT ENOUGH INFO claims, this version adds sentences retrieved by
a FEVER system, so every claim has evidence text that does *not* settle it.
That is exactly our verifier's question: given this evidence, is the claim
supported, contradicted, or not addressed?

Our splits: dev is sampled from their `valid` file, test from their `test`
file. We never use `train` for anything except the leakage check below.
"""

import re
from pathlib import Path
from typing import Any

from groundcheck.evaluation.sources import raw_path
from groundcheck.evaluation.splits import proportional_counts, read_jsonl, sample_per_stratum
from groundcheck.evaluation.types import EvalExample
from groundcheck.schemas import Label

LABEL_MAP = {
    "SUPPORTS": Label.SUPPORTED,
    "REFUTES": Label.CONTRADICTED,
    "NOT ENOUGH INFO": Label.NOT_ENOUGH_INFO,
}
SOURCE_FILE = {"dev": "fever/valid.jsonl", "test": "fever/test.jsonl"}

# FEVER text is tokenised in the Penn Treebank style: brackets are written as
# -LRB- / -RRB- and punctuation is split off with spaces. We undo that so
# the evidence reads like normal text (models were trained on normal text).
_PTB_TOKENS = {
    "-LRB-": "(",
    "-RRB-": ")",
    "-LSB-": "[",
    "-RSB-": "]",
    "-LCB-": "{",
    "-RCB-": "}",
    "``": '"',
    "''": '"',
}
_SPACE_BEFORE = re.compile(r"\s+([,.;:!?%)\]}]|'s\b|n't\b)")
_SPACE_AFTER = re.compile(r"([(\[{])\s+")


def detokenize(text: str) -> str:
    """'Jackie -LRB- 2016 film -RRB- , by X .' -> 'Jackie (2016 film), by X.'"""
    for token, char in _PTB_TOKENS.items():
        text = text.replace(token, char)
    text = " ".join(text.split())  # collapse runs of spaces left by the replacements
    text = _SPACE_BEFORE.sub(r"\1", text)
    return _SPACE_AFTER.sub(r"\1", text)


def page_title(page_id: str) -> str:
    """'Jackie_-LRB-2016_film-RRB-' -> 'Jackie (2016 film)'."""
    return detokenize(
        page_id.replace("_", " ").replace("-LRB-", " -LRB- ").replace("-RRB-", " -RRB- ")
    )


def evidence_texts(row: dict[str, Any]) -> tuple[str, ...]:
    # Each evidence item is [page_id, sentence_number, sentence]. The page title
    # is prepended because FEVER sentences often say "He" or "It" instead of the
    # subject's name, which only the title supplies.
    return tuple(
        f"{page_title(page)}: {detokenize(sentence)}" for page, _, sentence in row["evidence"]
    )


def _normalise_claim(text: str) -> str:
    return " ".join(text.lower().split())


def build_manifest(
    split: str, n: int, seed: int, raw_dir: Path
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Choose the examples of one split. Returns (manifest rows, build statistics)."""
    rows = read_jsonl(raw_path(SOURCE_FILE[split], raw_dir))
    train_claims = {
        _normalise_claim(r["claim"]) for r in read_jsonl(raw_path("fever/train.jsonl", raw_dir))
    }
    # 1. Leakage check: drop claims whose exact text also occurs in FEVER train,
    #    because some models we evaluate (M4) were trained on FEVER train.
    leaked = [r for r in rows if _normalise_claim(r["claim"]) in train_claims]
    clean = [r for r in rows if _normalise_claim(r["claim"]) not in train_claims]
    # 2. The same original claim can appear in several rows (one per alternative
    #    evidence set). Keep the first row per claim so no claim is counted twice.
    seen: set[int] = set()
    unique = []
    for r in clean:
        if r["original_id"] not in seen:
            seen.add(r["original_id"])
            unique.append(r)
    # 3. Stratified sample: same label proportions as the deduplicated pool.
    sizes: dict[str, int] = {}
    for r in unique:
        sizes[r["label"]] = sizes.get(r["label"], 0) + 1
    counts = proportional_counts(sizes, n)
    sample = sample_per_stratum(unique, lambda r: r["label"], lambda r: r["id"], counts, seed)
    manifest = [
        {"id": r["id"], "original_id": r["original_id"], "label": LABEL_MAP[r["label"]].value}
        for r in sample
    ]
    stats = {
        "source_file": SOURCE_FILE[split],
        "rows_in_source": len(rows),
        "dropped_leaked_claims": len(leaked),
        "rows_after_dedup": len(unique),
        "pool_label_counts": sizes,
        "sampled": n,
        "sampled_label_counts": {LABEL_MAP[k].value: v for k, v in counts.items()},
        "seed": seed,
    }
    return manifest, stats


def load(manifest: Path, raw_dir: Path) -> list[EvalExample]:
    entries = read_jsonl(manifest)
    split = "dev" if manifest.stem.endswith("_dev") else "test"
    rows = {r["id"]: r for r in read_jsonl(raw_path(SOURCE_FILE[split], raw_dir))}
    examples = []
    for entry in entries:
        row = rows[entry["id"]]
        label = LABEL_MAP[row["label"]]
        # The manifest stores the label too, as a cross-check of the mapping.
        if label.value != entry["label"]:
            raise ValueError(f"label mismatch for {entry['id']}")
        examples.append(
            EvalExample(
                id=entry["id"],
                dataset="fever",
                claim=row["claim"].strip(),
                evidence=evidence_texts(row),
                label=label,
                group=str(row["original_id"]),
            )
        )
    return examples
