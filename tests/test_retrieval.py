import os
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from groundcheck.evaluation.datasets.fever_retrieval import corpus_id, gold_evidence, page_source
from groundcheck.retrieval.base import Hit, retrieve, top_k
from groundcheck.retrieval.bm25 import BM25Ranker, tokens
from groundcheck.retrieval.chunking import chunk_source, chunk_sources, index_text
from groundcheck.retrieval.dense import DenseRanker
from groundcheck.retrieval.hybrid import HybridRanker
from groundcheck.retrieval.models import MODELS, FloatArray, ModelSpec
from groundcheck.retrieval.rerank import RerankRanker
from groundcheck.schemas import Source

REPO = Path(__file__).resolve().parents[1]
CAFE = Source(
    id="s1",
    title="Blue Cafe",
    text="The Blue Cafe opened in 1990. It serves vegan pizza.\nIts owner is Ana Ruiz.",
)


# ---------- chunking ----------


def test_one_sentence_passages_keep_exact_spans() -> None:
    passages = chunk_source(CAFE)
    assert [p.text for p in passages] == [
        "The Blue Cafe opened in 1990.",
        "It serves vegan pizza.",
        "Its owner is Ana Ruiz.",
    ]
    assert all(p.span.slice(CAFE.text) == p.text for p in passages)
    assert [p.id for p in passages] == ["s1#0", "s1#1", "s1#2"]


def test_wider_windows_cover_consecutive_sentences() -> None:
    passages = chunk_source(CAFE, window=2)
    assert len(passages) == 2
    assert passages[0].text == "The Blue Cafe opened in 1990. It serves vegan pizza."
    assert passages[1].text == "Its owner is Ana Ruiz."
    with pytest.raises(ValueError):
        chunk_source(CAFE, window=0)


def test_index_text_adds_the_title() -> None:
    passage = chunk_source(CAFE)[1]
    assert index_text(passage, "Blue Cafe") == "Blue Cafe: It serves vegan pizza."
    assert index_text(passage, None) == "It serves vegan pizza."


# ---------- shared helpers ----------


def test_top_k_is_sorted_deterministic_and_clamped() -> None:
    assert top_k([0.1, 0.9, 0.9, 0.5], 3) == [Hit(1, 0.9), Hit(2, 0.9), Hit(3, 0.5)]
    assert len(top_k([1.0, 2.0], 10)) == 2


# ---------- BM25 ----------


def test_bm25_tokens_drop_stopwords() -> None:
    assert tokens("The cafe opened in 1990") == ["cafe", "opened", "1990"]


def test_bm25_ranks_exact_terms_first() -> None:
    docs = ["The cafe opened in 1985.", "The cafe opened in 1990.", "Pizza is vegan here."]
    [hits] = BM25Ranker().rank(["opened in 1990"], docs, k=2)
    assert hits[0].index == 1
    assert len(hits) == 2


def test_bm25_query_without_content_words_returns_nothing() -> None:
    assert BM25Ranker().rank(["the of and"], ["The cafe."], k=3) == [[]]


# ---------- fakes for model-based rankers ----------

VOCAB = ("cafe", "pizza", "owner", "1990")
FAKE_SPEC = ModelSpec("fake/repo", "0" * 40, "MIT", max_length=8, pooling="mean")


class FakeEncoder:
    """Vector = counts of four words, normalised: enough to test the plumbing."""

    name = "fake"
    spec = FAKE_SPEC

    def __init__(self) -> None:
        self.query_flags: list[bool] = []

    def encode(self, texts: Sequence[str], *, queries: bool = False) -> FloatArray:
        self.query_flags.append(queries)
        vectors = np.array(
            [[t.lower().count(w) for w in VOCAB] for t in texts], dtype=np.float32
        ) + np.float32(1e-3)
        normalised = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        return np.asarray(normalised, dtype=np.float32)


class FakeScorer:
    """Cross-encoder stand-in: scores a pair by passage length (longer = better)."""

    name = "fake-ce"
    spec = ModelSpec("fake/ce", "0" * 40, "MIT", max_length=8, pooling="none")

    def __init__(self) -> None:
        self.pairs: list[tuple[str, str]] = []

    def score(self, pairs: Sequence[tuple[str, str]]) -> FloatArray:
        self.pairs.extend(pairs)
        return np.array([len(p) for _, p in pairs], dtype=np.float32)


class FixedRanker:
    """Returns a fixed ranking for every query."""

    version = "1"

    def __init__(self, name: str, order: list[int]) -> None:
        self.name = name
        self.order = order

    def params(self) -> dict[str, Any]:
        return {}

    def rank(self, queries: Sequence[str], documents: Sequence[str], k: int) -> list[list[Hit]]:
        return [[Hit(i, 1.0 / (r + 1)) for r, i in enumerate(self.order[:k])] for _ in queries]


# ---------- dense, hybrid, rerank ----------


def test_dense_ranks_by_cosine_and_marks_queries() -> None:
    encoder = FakeEncoder()
    docs = ["pizza pizza", "owner owner", "cafe 1990"]
    [hits] = DenseRanker(encoder).rank(["who is the owner"], docs, k=1)
    assert hits[0].index == 1
    assert encoder.query_flags == [False, True]  # documents first, then queries


def test_rrf_fusion_arithmetic() -> None:
    a = FixedRanker("a", [0, 1, 2])
    b = FixedRanker("b", [2, 0, 1])
    [hits] = HybridRanker([a, b], rrf_k=60).rank(["q"], ["d0", "d1", "d2"], k=3)
    # doc0: 1/61 + 1/62; doc2: 1/63 + 1/61; doc1: 1/62 + 1/63
    assert [h.index for h in hits] == [0, 2, 1]
    assert hits[0].score == pytest.approx(1 / 61 + 1 / 62)


def test_rerank_only_scores_first_stage_candidates() -> None:
    scorer = FakeScorer()
    docs = ["a", "bbbb", "cc", "ddddddd"]
    ranker = RerankRanker(FixedRanker("first", [0, 1, 2, 3]), scorer, depth=3)
    [hits] = ranker.rank(["q"], docs, k=2)
    assert len(scorer.pairs) == 3  # doc 3 was never shown to the cross-encoder
    assert [h.index for h in hits] == [1, 2]  # longest of the three candidates first


def test_retrieve_maps_hits_back_to_passages_with_titles() -> None:
    passages = chunk_sources([CAFE])
    encoder = FakeEncoder()
    [[top]] = retrieve(["owner"], [CAFE], passages, DenseRanker(encoder), k=1)
    assert top.passage.text == "Its owner is Ana Ruiz."
    assert retrieve(["x"], [CAFE], [], DenseRanker(encoder), k=1) == [[]]


# ---------- model registry ----------


def test_models_are_pinned_to_commits() -> None:
    for spec in MODELS.values():
        assert re.fullmatch(r"[0-9a-f]{40}", spec.revision)
    assert MODELS["ms-marco-MiniLM-L6-v2"].pooling == "none"


# ---------- benchmark helpers ----------


def test_corpus_ids_and_gold_evidence() -> None:
    assert corpus_id("Aloha_-LRB-film-RRB-") == "Aloha_(film)"
    row = {"evidence": [["A_-LRB-b-RRB-", "0", "X -LRB- y -RRB- ."]] * 2}
    assert gold_evidence(row) == [("A_(b)", "X (y).")]
    assert page_source("p", "P", "Hi -LRB- there -RRB- .").text == "Hi (there)."


PAGES = REPO / "data" / "derived" / "fever_retrieval_dev_pages.jsonl"


@pytest.mark.skipif(not PAGES.exists(), reason="run eval/prepare_retrieval.py first")
def test_dev_gold_spans_point_at_real_sentences() -> None:
    from groundcheck.evaluation.datasets.fever_retrieval import load

    examples = load(
        REPO / "eval" / "splits" / "fever_retrieval_dev.jsonl", PAGES, "dev", REPO / "data" / "raw"
    )
    assert len(examples) == 666
    for ex in examples:
        sources = {s.id: s for s in ex.sources}
        assert len(ex.sources) == len({g.source_id for g in ex.gold}) + 4
        for g in ex.gold:
            assert g.span.slice(sources[g.source_id].text).strip()


@pytest.mark.skipif(
    os.environ.get("GROUNDCHECK_TEST_MODELS") != "1",
    reason="downloads models; set GROUNDCHECK_TEST_MODELS=1",
)
def test_real_models_rank_the_obvious_passage_first() -> None:
    from groundcheck.retrieval.models import CrossEncoder, Encoder

    docs = ["Berlin has about 3.7 million inhabitants.", "Berlin is known for its museums."]
    query = ["How many people live in Berlin?"]
    for name in ("bge-small-en-v1.5", "all-MiniLM-L6-v2"):
        [hits] = DenseRanker(Encoder(name, REPO / "models")).rank(query, docs, k=2)
        assert hits[0].index == 0
    scorer = CrossEncoder("ms-marco-MiniLM-L6-v2", REPO / "models")
    scores = scorer.score([(query[0], docs[0]), (query[0], docs[1])])
    assert scores[0] > scores[1]


# ---------- factory ----------


def test_factory_builds_bm25_without_models_and_rejects_unknown_names(tmp_path: Path) -> None:
    from groundcheck.retrieval.factory import DEFAULT_RANKER, RANKERS, make_ranker

    assert DEFAULT_RANKER in RANKERS
    assert make_ranker("bm25", tmp_path).name == "bm25"
    assert not any(tmp_path.iterdir())  # nothing was downloaded
    with pytest.raises(ValueError, match="unknown ranker"):
        make_ranker("magic", tmp_path)
