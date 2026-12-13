"""The interface every ranker follows, and the step that turns ranks into passages."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple, Protocol

from groundcheck.retrieval.chunking import index_text
from groundcheck.schemas import Passage, Source


@dataclass(frozen=True, slots=True)
class Hit:
    index: int  # position in the documents list given to rank()
    score: float  # higher is better; only comparable within one ranker and query


class Ranker(Protocol):
    """Ranks plain strings, so it knows nothing about sources or spans.

    All queries of one request are ranked together: the document index (BM25
    statistics, document embeddings) is built once per request, not per claim.
    """

    name: str
    version: str

    def params(self) -> dict[str, Any]: ...

    def rank(self, queries: Sequence[str], documents: Sequence[str], k: int) -> list[list[Hit]]:
        """Top-k hits per query, best first. k larger than len(documents) is allowed."""
        ...


class ScoredPassage(NamedTuple):
    passage: Passage
    score: float


def retrieve(
    claims: Sequence[str],
    sources: Sequence[Source],
    passages: Sequence[Passage],
    ranker: Ranker,
    k: int,
) -> list[list[ScoredPassage]]:
    """Top-k passages for each claim."""
    titles = {s.id: s.title for s in sources}
    documents = [index_text(p, titles.get(p.source_id)) for p in passages]
    if not claims or not documents:
        return [[] for _ in claims]
    return [
        [ScoredPassage(passages[h.index], h.score) for h in hits]
        for hits in ranker.rank(claims, documents, k)
    ]


def top_k(scores: Sequence[float], k: int) -> list[Hit]:
    """Indices of the k highest scores, best first; ties broken by position so
    results are deterministic."""
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    return [Hit(i, float(scores[i])) for i in order[:k]]
