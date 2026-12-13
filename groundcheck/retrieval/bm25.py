"""BM25 keyword ranking (ADR 0009).

BM25 scores a document by how many query words it contains, weighting rare
words more (inverse document frequency) and damping both repeated words (k1)
and long documents (b). It is exact about names, numbers and dates, which
embeddings tend to blur.
"""

from collections.abc import Sequence
from typing import Any

import bm25s

from groundcheck.retrieval.base import Hit, top_k
from groundcheck.text import STOPWORDS, word_tokens


def tokens(text: str) -> list[str]:
    """Same lowercase tokens and stopword list as the rest of GroundCheck."""
    return [t for t in word_tokens(text) if t not in STOPWORDS]


class BM25Ranker:
    name = "bm25"
    version = "1"

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b

    def params(self) -> dict[str, Any]:
        return {"k1": self.k1, "b": self.b}

    def rank(self, queries: Sequence[str], documents: Sequence[str], k: int) -> list[list[Hit]]:
        # The index is built per request: statistics such as "how rare is this
        # word" are computed over this request's passages only.
        index = bm25s.BM25(k1=self.k1, b=self.b)
        index.index([tokens(d) for d in documents], show_progress=False)
        results: list[list[Hit]] = []
        for query in queries:
            query_tokens = tokens(query)
            if not query_tokens:
                results.append([])
                continue
            results.append(top_k(index.get_scores(query_tokens).tolist(), k))
        return results
