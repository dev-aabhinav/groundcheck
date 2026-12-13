"""Build a ranker by name, so the API and the evaluation scripts build the same thing.

The default (ADR 0026) is BM25 + cross-encoder re-ranking: on dev it tied
with hybrid + re-ranking on hit@5 (paired difference +0.003, interval
including 0) and was about 4.5 times faster per request.
"""

from pathlib import Path

from groundcheck.retrieval.base import Ranker
from groundcheck.retrieval.bm25 import BM25Ranker
from groundcheck.retrieval.dense import DenseRanker
from groundcheck.retrieval.hybrid import HybridRanker
from groundcheck.retrieval.models import CrossEncoder, Encoder
from groundcheck.retrieval.rerank import RerankRanker

RANKERS = (
    "bm25",
    "dense-minilm",
    "dense-bge",
    "dense-bge-instruct",
    "hybrid",
    "hybrid-rerank",
    "bm25-rerank",
)
DEFAULT_RANKER = "bm25-rerank"
TOP_K = 5  # passages per claim handed to the verifier; also the headline hit@k
HYBRID_ENCODER = "bge-small-en-v1.5"  # chosen on dev by hit@5 (ADR 0026)
CROSS_ENCODER = "ms-marco-MiniLM-L6-v2"
RERANK_DEPTH = 20


def make_ranker(name: str, model_dir: Path) -> Ranker:
    """Models are downloaded on first use into model_dir and cached there."""

    def dense(model: str) -> DenseRanker:
        return DenseRanker(Encoder(model, model_dir))

    if name == "bm25":
        return BM25Ranker()
    if name == "dense-minilm":
        return dense("all-MiniLM-L6-v2")
    if name == "dense-bge":
        return dense("bge-small-en-v1.5")
    if name == "dense-bge-instruct":
        return dense("bge-small-en-v1.5+instruction")
    if name == "bm25-rerank":
        return RerankRanker(BM25Ranker(), CrossEncoder(CROSS_ENCODER, model_dir), RERANK_DEPTH)
    hybrid = HybridRanker([BM25Ranker(), dense(HYBRID_ENCODER)])
    if name == "hybrid":
        return hybrid
    if name == "hybrid-rerank":
        return RerankRanker(hybrid, CrossEncoder(CROSS_ENCODER, model_dir), RERANK_DEPTH)
    raise ValueError(f"unknown ranker {name!r}; choose from {RANKERS}")
