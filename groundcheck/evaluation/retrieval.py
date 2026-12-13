"""Score a ranker on the retrieval benchmark.

Newsroom picture: for each statement, did the researcher put the archive
sentence that settles it near the top of the pile?

A retrieved passage *finds* a gold sentence when it comes from the same page
and its span overlaps the gold sentence's span. Metrics per query, averaged
over queries:
- hit@k: at least one gold sentence is in the top k (the verifier can then
  see some decisive evidence); the headline is hit@5, because the verifier
  reads the top 5 by default;
- evidence recall@k: the share of the query's gold sentences in the top k
  (matters for the 12% of claims that need two or more sentences);
- MRR@10: 1 / rank of the first gold passage (0 if none in the top 10).
Intervals: bootstrap over FEVER claim groups, as in M1.
"""

import time
from collections.abc import Sequence
from typing import Any

import numpy as np

from groundcheck.evaluation.bootstrap import IndexArray, bootstrap
from groundcheck.evaluation.datasets.fever_retrieval import RetrievalExample
from groundcheck.retrieval.base import Ranker, ScoredPassage, retrieve
from groundcheck.retrieval.chunking import chunk_sources

KS = (1, 3, 5, 10)
MAX_K = max(KS)


def found(passage: ScoredPassage, example: RetrievalExample) -> list[bool]:
    """Which of the example's gold sentences this passage contains."""
    p = passage.passage
    return [
        g.source_id == p.source_id and g.span.start < p.span.end and p.span.start < g.span.end
        for g in example.gold
    ]


def query_scores(ranked: Sequence[ScoredPassage], example: RetrievalExample) -> dict[str, float]:
    marks = [found(p, example) for p in ranked[:MAX_K]]
    first = next((rank for rank, m in enumerate(marks, start=1) if any(m)), None)
    scores = {"mrr@10": 1.0 / first if first else 0.0}
    for k in KS:
        covered = [any(m[g] for m in marks[:k]) for g in range(len(example.gold))]
        scores[f"hit@{k}"] = float(any(covered))
        scores[f"evidence_recall@{k}"] = sum(covered) / len(covered)
    return scores


def run_ranker(
    examples: Sequence[RetrievalExample], ranker: Ranker, window: int
) -> list[dict[str, Any]]:
    """One request per example: chunk its sources, rank, time it, score it."""
    rows = []
    for ex in examples:
        started = time.perf_counter()
        passages = chunk_sources(ex.sources, window)
        [ranked] = retrieve([ex.query], ex.sources, passages, ranker, MAX_K)
        latency_ms = (time.perf_counter() - started) * 1000
        rows.append(
            {
                "id": ex.id,
                "group": ex.group,
                "n_passages": len(passages),
                "latency_ms": latency_ms,
                "top": [[p.passage.id, round(p.score, 6)] for p in ranked],
                **query_scores(ranked, ex),
            }
        )
    return rows


def summarise(rows: Sequence[dict[str, Any]], n_resamples: int = 1000) -> dict[str, Any]:
    names = ["mrr@10", *(f"{m}@{k}" for m in ("hit", "evidence_recall") for k in KS)]
    columns = {n: np.array([r[n] for r in rows], dtype=np.float64) for n in names}

    def metrics(idx: IndexArray) -> dict[str, float]:
        return {n: float(columns[n][idx].mean()) for n in names}

    intervals = bootstrap(metrics, [r["group"] for r in rows], n_resamples=n_resamples)
    latency = np.array([r["latency_ms"] for r in rows])
    return {
        "n_queries": len(rows),
        "n_groups": len({r["group"] for r in rows}),
        "mean_passages_per_request": float(np.mean([r["n_passages"] for r in rows])),
        "latency_ms_per_request": {
            "mean": float(latency.mean()),
            "p50": float(np.percentile(latency, 50)),
            "p95": float(np.percentile(latency, 95)),
        },
        **{n: {"value": i.value, "ci_low": i.low, "ci_high": i.high} for n, i in intervals.items()},
    }
