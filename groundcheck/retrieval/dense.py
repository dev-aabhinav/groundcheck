"""Embedding (dense) ranking with exact NumPy search (ADRs 0010, 0014).

Every passage and claim becomes a unit vector; the score is their dot product
(cosine similarity). With tens to hundreds of passages per request, one small
matrix product is exact and fast, so no vector index library is needed.
"""

from collections.abc import Sequence
from typing import Any

from groundcheck.retrieval.base import Hit, top_k
from groundcheck.retrieval.models import TextEncoder


class DenseRanker:
    version = "1"

    def __init__(self, encoder: TextEncoder) -> None:
        self.encoder = encoder
        self.name = f"dense:{encoder.name}"

    def params(self) -> dict[str, Any]:
        spec = self.encoder.spec
        return {"model": spec.repo, "revision": spec.revision, "query_prefix": spec.query_prefix}

    def rank(self, queries: Sequence[str], documents: Sequence[str], k: int) -> list[list[Hit]]:
        doc_vectors = self.encoder.encode(documents)
        query_vectors = self.encoder.encode(queries, queries=True)
        similarity = query_vectors @ doc_vectors.T  # (queries, documents)
        return [top_k(row.tolist(), k) for row in similarity]
