"""RAGTruth: real LLM answers written from retrieved context, with
human-annotated hallucination spans (Niu et al., 2024; MIT licence).

Each response was produced by an LLM from a given context (news article to
summarise, web passages to answer a question from, or business data to
describe). Annotators marked the words that the context does not support.

We turn each response into sentence-level examples:
- a sentence overlapping a "Conflict" span        -> contradicted
- else, one overlapping a "Baseless Info" span    -> not_enough_info
- otherwise                                       -> supported
Conflict wins because "the context says otherwise" is the more serious
finding. Spans marked `implicit_true` (true in the world but absent from the
context) still count as not_enough_info: GroundCheck asks "is it supported by
the sources?", not "is it true?".

Our dev split samples responses from RAGTruth's `train` split (we never
train on it), our test split from RAGTruth's `test` split. The two splits use
disjoint source documents.
"""

import json
from pathlib import Path
from typing import Any

from groundcheck.evaluation.sources import raw_path
from groundcheck.evaluation.splits import read_jsonl, sample_per_stratum
from groundcheck.evaluation.types import EvalExample
from groundcheck.schemas import Label, Span
from groundcheck.text import split_sentences, word_tokens

UPSTREAM_SPLIT = {"dev": "train", "test": "test"}
MIN_WORDS = 4  # shorter "sentences" are fragments or headings, not claims


def sentence_label(sentence: Span, hallucinations: list[dict[str, Any]]) -> Label:
    """Map the hallucination spans that overlap a sentence to one label."""
    # Two half-open ranges overlap when each starts before the other ends.
    kinds = [
        h["label_type"]
        for h in hallucinations
        if h["start"] < sentence.end and h["end"] > sentence.start
    ]
    if any("Conflict" in k for k in kinds):
        return Label.CONTRADICTED
    if any("Baseless" in k for k in kinds):
        return Label.NOT_ENOUGH_INFO
    return Label.SUPPORTED


def is_claim_like(text: str) -> bool:
    """Drop fragments ("Sure!") and headings ("Here is a summary:")."""
    return len(word_tokens(text)) >= MIN_WORDS and not text.rstrip().endswith(":")


def context_text(source: dict[str, Any]) -> str:
    """The context the LLM was given, as plain text (the question is not evidence)."""
    info = source["source_info"]
    if source["task_type"] == "QA":
        return str(info["passages"]).strip()
    if isinstance(info, str):
        return info.strip()
    # Data2txt: structured business data; pretty-printed JSON keeps it readable.
    return json.dumps(info, indent=1, ensure_ascii=False)


def _load_raw(raw_dir: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    responses = read_jsonl(raw_path("ragtruth/response.jsonl", raw_dir))
    sources = {
        s["source_id"]: s for s in read_jsonl(raw_path("ragtruth/source_info.jsonl", raw_dir))
    }
    return responses, sources


def build_manifest(
    split: str, responses_per_task: int, seed: int, raw_dir: Path
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    responses, sources = _load_raw(raw_dir)
    pool = [
        r
        for r in responses
        # Refusals and truncated outputs have no real claims to check.
        if r["split"] == UPSTREAM_SPLIT[split] and r["quality"] == "good"
    ]
    task = {r["id"]: sources[r["source_id"]]["task_type"] for r in pool}
    tasks = sorted(set(task.values()))
    chosen = sample_per_stratum(
        pool,
        lambda r: task[r["id"]],
        lambda r: r["id"],
        {t: responses_per_task for t in tasks},
        seed,
    )
    manifest: list[dict[str, Any]] = []
    span_text_mismatches = 0
    dropped_fragments = 0
    for r in chosen:
        text = r["response"]
        span_text_mismatches += sum(text[h["start"] : h["end"]] != h["text"] for h in r["labels"])
        for i, span in enumerate(split_sentences(text)):
            if not is_claim_like(span.slice(text)):
                dropped_fragments += 1
                continue
            manifest.append(
                {
                    "id": f"{r['id']}:{i}",
                    "response_id": r["id"],
                    "start": span.start,
                    "end": span.end,
                    "label": sentence_label(span, r["labels"]).value,
                }
            )
    label_counts: dict[str, int] = {}
    for m in manifest:
        label_counts[m["label"]] = label_counts.get(m["label"], 0) + 1
    stats = {
        "upstream_split": UPSTREAM_SPLIT[split],
        "eligible_responses": len(pool),
        "responses_per_task": responses_per_task,
        "tasks": tasks,
        "sentences": len(manifest),
        "dropped_fragments": dropped_fragments,
        "label_counts": label_counts,
        "hallucination_spans_whose_text_differs_from_offsets": span_text_mismatches,
        "seed": seed,
    }
    return manifest, stats


def load(manifest: Path, raw_dir: Path) -> list[EvalExample]:
    responses, sources = _load_raw(raw_dir)
    by_id = {r["id"]: r for r in responses}
    examples = []
    for entry in read_jsonl(manifest):
        response = by_id[entry["response_id"]]
        source = sources[response["source_id"]]
        span = Span(start=entry["start"], end=entry["end"])
        label = sentence_label(span, response["labels"])
        if label.value != entry["label"]:
            raise ValueError(f"label mismatch for {entry['id']}")
        examples.append(
            EvalExample(
                id=entry["id"],
                dataset="ragtruth",
                claim=span.slice(response["response"]),
                evidence=(context_text(source),),
                label=label,
                group=entry["response_id"],
                subset=source["task_type"],
            )
        )
    return examples
