# 0010: Open sentence-transformers model for embeddings

- **Status:** accepted; runtime superseded by ADR 0025 (ONNX Runtime) and checkpoint chosen in ADR 0026 (bge-small-en-v1.5, used only when a dense or hybrid ranker is selected)
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M3)

## Context
Keyword search misses paraphrases ("adhesive" vs. "glue"). Dense embeddings map text to vectors where similar meanings are close, catching those matches. It must run on CPU in well under a second for a typical request.

## Decision
A small open sentence-transformers bi-encoder, run locally. Candidates to compare on retrieval recall@k in M3: `BAAI/bge-small-en-v1.5` and `sentence-transformers/all-MiniLM-L6-v2` (both small, permissively licensed). The winner is recorded in an M3 ADR with the measurement. Model availability and licences are verified when downloaded in M3.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Hosted embeddings API | Per-call cost, network latency, and user text leaves our server; also an extra API key for every developer. |
| Large embedding models (>1B parameters) | Too slow on CPU for per-request indexing. |
| No embeddings (BM25 only) | Misses paraphrases; the hybrid is measured against BM25 alone in M3 so we keep it only if it helps. |

## Consequences
Model weights (tens of MB) are downloaded once and cached; Docker image grows. CPU inference cost grows with the number of passages per request, bounded by the request size limit in M6.

## How I would explain this in an interview
Embeddings catch meaning when the words differ, BM25 catches exact names and numbers, and I fuse both. I chose a small local model so it runs on a CPU with no per-call cost, and I picked between candidates by measured recall, not by reputation.
