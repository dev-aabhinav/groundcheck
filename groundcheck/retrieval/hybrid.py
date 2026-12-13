"""Hybrid ranking: fuse keyword and embedding rankings with Reciprocal Rank Fusion.

RRF gives each document 1 / (rrf_k + rank) from every ranker and adds them
up. It uses ranks, not raw scores, so BM25 scores (unbounded) and cosine
similarities (-1 to 1) never need to be put on one scale. rrf_k = 60 is the
value from the original RRF paper (Cormack et al., 2009) and is not tuned here.
"""

from collections.abc import Sequence
from typing import Any

from groundcheck.retrieval.base import Hit, Ranker


class HybridRanker:
    version = "1"

    def __init__(self, rankers: Sequence[Ranker], depth: int = 50, rrf_k: int = 60) -> None:
        self.rankers = list(rankers)
        self.depth = depth  # how far down each ranker's list counts
        self.rrf_k = rrf_k
        self.name = "hybrid(" + "+".join(r.name for r in self.rankers) + ")"

    def params(self) -> dict[str, Any]:
        return {
            "depth": self.depth,
            "rrf_k": self.rrf_k,
            "rankers": {r.name: r.params() for r in self.rankers},
        }

    def rank(self, queries: Sequence[str], documents: Sequence[str], k: int) -> list[list[Hit]]:
        per_ranker = [r.rank(queries, documents, self.depth) for r in self.rankers]
        results = []
        for q in range(len(queries)):
            fused: dict[int, float] = {}
            for hits in per_ranker:
                for rank, hit in enumerate(hits[q], start=1):
                    fused[hit.index] = fused.get(hit.index, 0.0) + 1.0 / (self.rrf_k + rank)
            order = sorted(fused, key=lambda i: (-fused[i], i))[:k]
            results.append([Hit(i, fused[i]) for i in order])
        return results
