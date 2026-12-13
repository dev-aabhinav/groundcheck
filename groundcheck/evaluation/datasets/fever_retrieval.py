"""Retrieval benchmark: find a FEVER claim's gold evidence sentence among the
sentences of a handful of Wikipedia pages.

Newsroom picture: the researcher is handed the reporter's statement and a
small pile of archive pages (the right ones plus a few unrelated ones) and must
put the sentence that settles it at the top of the pile.

How one example (one "request") is built:
- query: a FEVER claim from our fever_{dev,test} manifest whose label is
  supported or contradicted (only those have gold evidence sentences);
- sources: every Wikipedia page that holds a gold sentence, plus
  N_DISTRACTORS pages drawn at random (seeded) from the gold pages of *other*
  claims in the same split;
- gold: the (page, line) pairs of the gold evidence sentences.

This matches the product's situation (a few sources per answer, tens to a few
hundred passages), unlike retrieval over all of Wikipedia. Pages come from the
FEVER 2017 Wikipedia dump (intro sections only), as distributed by BEIR.

The BEIR copy has no line numbers, so each gold sentence is located by its
text: both the page and FEVER's evidence sentence are detokenised the same
way, and the gold span is where the evidence text occurs in the page. (When
the benchmark was built, every gold sentence of both splits was found.)

The pages needed are copied out of the 1.9 GB dump once into a small
git-ignored file (`data/derived/fever_retrieval_<split>_pages.jsonl`) whose
checksum is recorded in the manifest's meta file.
"""

import random
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from groundcheck.evaluation.datasets.fever import SOURCE_FILE, detokenize
from groundcheck.evaluation.sources import raw_path
from groundcheck.evaluation.splits import read_jsonl
from groundcheck.schemas import Source, Span

N_DISTRACTORS = 4
QUERY_LABELS = ("supported", "contradicted")


class GoldSentence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str  # the FEVER page id
    span: Span  # where the gold line sits in that source's text


class RetrievalExample(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    query: str
    sources: tuple[Source, ...]
    gold: tuple[GoldSentence, ...]
    group: str  # FEVER original_id, for the bootstrap


def corpus_id(fever_page_id: str) -> str:
    """FEVER writes 'Aloha_-LRB-film-RRB-'; BEIR writes 'Aloha_(film)'."""
    return fever_page_id.replace("-LRB-", "(").replace("-RRB-", ")").replace("-COLON-", ":")


def gold_evidence(row: dict[str, Any]) -> list[tuple[str, str]]:
    """Distinct (BEIR page id, detokenised sentence) evidence pairs, in order."""
    pairs: list[tuple[str, str]] = []
    for page, _line, text in row["evidence"]:
        pair = (corpus_id(page), detokenize(text))
        if pair not in pairs:
            pairs.append(pair)
    return pairs


def extract_pages(page_ids: Iterable[str], raw_dir: Path) -> dict[str, tuple[str, str]]:
    """{page id: (title, raw text)} for the wanted pages only."""
    import pyarrow.compute as pc  # eval-only dependency, imported where used
    import pyarrow.parquet as pq

    wanted = pc.cast(sorted(set(page_ids)), "large_string")
    table = pq.read_table(raw_path("beir_fever/corpus.parquet", raw_dir))
    table = table.filter(pc.is_in(table["_id"], value_set=wanted))
    columns = (table[c].to_pylist() for c in ("_id", "title", "text"))
    return {i: (title, text) for i, title, text in zip(*columns, strict=True)}


def page_source(page_id: str, title: str, raw_text: str) -> Source:
    return Source(id=page_id, title=title, text=detokenize(raw_text))


def build_manifest(
    split: str, fever_manifest: Path, seed: int, raw_dir: Path
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, tuple[str, str]]]:
    """Manifest rows, build statistics, and the pages (title, raw text) the rows need."""
    entries = [e for e in read_jsonl(fever_manifest) if e["label"] in QUERY_LABELS]
    rows = {r["id"]: r for r in read_jsonl(raw_path(SOURCE_FILE[split], raw_dir))}
    evidence = {e["id"]: gold_evidence(rows[e["id"]]) for e in entries}
    pages = extract_pages((p for pairs in evidence.values() for p, _ in pairs), raw_dir)
    texts = {p: detokenize(text) for p, (_title, text) in pages.items()}

    kept: list[dict[str, Any]] = []
    dropped = {"missing_page": 0, "gold_text_not_in_page": 0}
    for e in sorted(entries, key=lambda e: e["id"]):
        pairs = evidence[e["id"]]
        if any(p not in texts for p, _ in pairs):
            dropped["missing_page"] += 1
            continue
        if any(sentence not in texts[p] for p, sentence in pairs):
            dropped["gold_text_not_in_page"] += 1
            continue
        # Offsets into the detokenised page text (first occurrence).
        gold = []
        for p, sentence in pairs:
            start = texts[p].index(sentence)
            gold.append([p, start, start + len(sentence)])
        kept.append({"id": e["id"], "gold": gold})

    # Distractors: gold pages of other claims in this split, never this claim's own.
    pool = sorted({g[0] for row in kept for g in row["gold"]})
    rng = random.Random(seed)
    for row in kept:
        own = {g[0] for g in row["gold"]}
        candidates = [p for p in pool if p not in own]
        row["pages"] = sorted(own) + sorted(rng.sample(candidates, N_DISTRACTORS))

    used = sorted({p for row in kept for p in row["pages"]})
    stats = {
        "fever_manifest": fever_manifest.name,
        "queries": len(kept),
        "dropped": dropped,
        "distractor_pages_per_query": N_DISTRACTORS,
        "distinct_pages": len(used),
        "multi_sentence_gold": sum(len(r["gold"]) > 1 for r in kept),
        "mean_page_chars": sum(len(texts[p]) for p in used) / len(used),
        "seed": seed,
    }
    return kept, stats, {p: pages[p] for p in used}


def load(manifest: Path, pages_file: Path, split: str, raw_dir: Path) -> list[RetrievalExample]:
    pages = {r["id"]: page_source(r["id"], r["title"], r["text"]) for r in read_jsonl(pages_file)}
    raw = {r["id"]: r for r in read_jsonl(raw_path(SOURCE_FILE[split], raw_dir))}
    return [
        RetrievalExample(
            id=entry["id"],
            query=raw[entry["id"]]["claim"].strip(),
            sources=tuple(pages[p] for p in entry["pages"]),
            gold=tuple(
                GoldSentence(source_id=p, span=Span(start=start, end=end))
                for p, start, end in entry["gold"]
            ),
            group=str(raw[entry["id"]]["original_id"]),
        )
        for entry in read_jsonl(manifest)
    ]
