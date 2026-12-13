# 0011: Open cross-encoder for re-ranking

- **Status:** accepted; kept, because M3 measured a significant gain (ADR 0026: hit@5 +0.035 over BM25 on test); runtime per ADR 0025
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M3)

## Context
Bi-encoders and BM25 score claim and passage independently, which is fast but coarse. A cross-encoder reads claim and passage *together*, which is more accurate but too slow to run on every passage.

## Decision
Two-stage retrieval: hybrid search picks the top ~20 candidates, then an open cross-encoder (candidate: `cross-encoder/ms-marco-MiniLM-L-6-v2`) re-scores them and we keep the top few for verification.

## Alternatives considered
| Option | Why rejected |
|---|---|
| No re-ranking | Simplest; it is the baseline in M3. If re-ranking does not improve recall@k enough to pay for its latency, we drop it. |
| LLM re-ranker | Paid call per claim on top of the judge; slower; harder to evaluate deterministically. |

## Consequences
Adds latency proportional to (claims × candidates). The candidate count is a tuning knob measured on the dev split only.

## How I would explain this in an interview
It is the standard retrieve-then-rerank pattern: cheap methods narrow hundreds of passages to twenty, and a more accurate cross-encoder that reads claim and passage together picks the best few. I only keep it if it measurably improves recall for its latency cost.
