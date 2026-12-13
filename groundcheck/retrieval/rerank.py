"""Two-stage retrieval: a fast ranker picks candidates, a cross-encoder re-orders them (ADR 0011).

The cross-encoder reads claim and passage together, so it can see that
"born in 1942" answers "How old is X?" even when the words differ. It runs
once per (claim, candidate) pair, so it only sees the first stage's top
`depth` candidates, never every passage.
"""

from collections.abc import Sequence
from typing import Any

from groundcheck.retrieval.base import Hit, Ranker
from groundcheck.retrieval.models import PairScorer


class RerankRanker:
    version = "1"

    def __init__(self, first_stage: Ranker, cross_encoder: PairScorer, depth: int = 20) -> None:
        self.first_stage = first_stage
        self.cross_encoder = cross_encoder
        self.depth = depth
        self.name = f"rerank:{cross_encoder.name}({first_stage.name})"

    def params(self) -> dict[str, Any]:
        spec = self.cross_encoder.spec
        return {
            "depth": self.depth,
            "model": spec.repo,
            "revision": spec.revision,
            "first_stage": {self.first_stage.name: self.first_stage.params()},
        }

    def rank(self, queries: Sequence[str], documents: Sequence[str], k: int) -> list[list[Hit]]:
        candidates = self.first_stage.rank(queries, documents, self.depth)
        pairs = [
            (queries[q], documents[h.index]) for q, hits in enumerate(candidates) for h in hits
        ]
        scores = self.cross_encoder.score(pairs).tolist() if pairs else []
        results: list[list[Hit]] = []
        offset = 0
        for hits in candidates:
            rescored = [Hit(h.index, scores[offset + j]) for j, h in enumerate(hits)]
            offset += len(hits)
            results.append(sorted(rescored, key=lambda h: (-h.score, h.index))[:k])
        return results
