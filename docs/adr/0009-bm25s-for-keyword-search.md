# 0009: BM25 keyword search with bm25s

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M3)

## Context
For each claim we must find the few passages (out of tens to hundreds per request) most likely to support or contradict it. Exact terms matter: names, numbers, dates. Embeddings alone often miss exact-match signals like "1969" or a rare surname.

## Decision
BM25 via the `bm25s` library, built in memory per request over that request's passages, fused with embedding search (ADR 0010) in M3.

## Alternatives considered
| Option | Why rejected |
|---|---|
| `rank_bm25` | Simple and well known, but pure-Python scoring is much slower; `bm25s` uses sparse matrices and has the same API shape. Either would work at our size; we take the faster one. |
| Elasticsearch / OpenSearch | A whole server to run for an index that lives for one request and holds a few hundred passages. |
| Postgres full-text search | Would require writing every passage to the database before searching it; ranking is less standard than BM25. |

## Consequences
No external service; index build is milliseconds at our scale. Tokenisation (lowercasing, stopwords, stemming) affects recall and is evaluated in M3.

## How I would explain this in an interview
BM25 is the classic keyword ranking: it rewards rare words that appear in both claim and passage, with diminishing returns for repetition. I build it in memory per request because the sources are small, so a search server would be pure overhead.
