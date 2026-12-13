import pytest

from groundcheck.evaluation.datasets.fever_retrieval import GoldSentence, RetrievalExample
from groundcheck.evaluation.retrieval import query_scores, summarise
from groundcheck.retrieval.base import ScoredPassage
from groundcheck.schemas import Passage, Source, Span

TEXT = "One. Two. Three."
SOURCES = (Source(id="a", text=TEXT), Source(id="b", text=TEXT))


def passage(source: str, start: int, end: int) -> ScoredPassage:
    p = Passage(
        id=f"{source}{start}",
        source_id=source,
        text=TEXT[start:end],
        span=Span(start=start, end=end),
    )
    return ScoredPassage(p, 1.0)


def example(*gold: tuple[str, int, int]) -> RetrievalExample:
    return RetrievalExample(
        id="q",
        query="q",
        sources=SOURCES,
        gold=tuple(GoldSentence(source_id=s, span=Span(start=a, end=b)) for s, a, b in gold),
        group="g",
    )


def test_gold_found_only_on_the_same_page_with_overlap() -> None:
    ex = example(("a", 5, 9))  # "Two."
    ranked = [passage("b", 5, 9), passage("a", 0, 4), passage("a", 5, 9)]
    s = query_scores(ranked, ex)
    assert s["hit@1"] == 0.0 and s["hit@3"] == 1.0
    assert s["mrr@10"] == pytest.approx(1 / 3)


def test_evidence_recall_counts_each_gold_sentence() -> None:
    ex = example(("a", 0, 4), ("a", 10, 16))
    s = query_scores([passage("a", 0, 4), passage("b", 0, 4)], ex)
    assert s["hit@1"] == 1.0
    assert s["evidence_recall@5"] == 0.5


def test_nothing_retrieved_scores_zero() -> None:
    s = query_scores([], example(("a", 0, 4)))
    assert s["mrr@10"] == 0.0 and s["hit@10"] == 0.0


def test_summary_has_intervals_and_latency() -> None:
    rows = [
        {
            "group": "g1",
            "n_passages": 6,
            "latency_ms": 2.0,
            **query_scores([passage("a", 0, 4)], example(("a", 0, 4))),
        },
        {
            "group": "g2",
            "n_passages": 6,
            "latency_ms": 4.0,
            **query_scores([], example(("a", 0, 4))),
        },
    ]
    m = summarise(rows, n_resamples=20)
    assert m["hit@1"]["value"] == 0.5
    assert m["latency_ms_per_request"]["mean"] == 3.0
