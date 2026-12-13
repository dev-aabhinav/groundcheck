# 0026: Default retrieval is BM25 with cross-encoder re-ranking, top 5 passages per claim

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M3

## Context
ADRs 0009–0011 planned hybrid search (BM25 + embeddings) followed by cross-encoder re-ranking, with re-ranking "kept only if M3 shows it improves recall@k" and the embedding checkpoint "chosen by measurement". Seven configurations were run on the dev split of the retrieval benchmark (ADR 0024). The headline metric (hit@5) and the rule "latency breaks ties" were fixed before the runs.

## Decision
- **Default:** BM25 picks the top 20 sentences, `cross-encoder/ms-marco-MiniLM-L6-v2` re-orders them, and the top **5** go to the verifier (`groundcheck/retrieval/factory.py`).
- **Embedding model inside hybrid** (kept as an option): `BAAI/bge-small-en-v1.5` without the query instruction. It had the best dense hit@5 on dev (0.962 vs 0.956 with the instruction and 0.943 for MiniLM; the differences are within the intervals).
- **Tie rule:** two configurations are tied when the 95% paired-bootstrap interval of their difference includes 0 (`eval/compare_runs.py`); the faster one wins.

## Evidence (dev, 666 claims, about 42 passages per request)
| Configuration | Hit@5 | Hit@1 | Mean latency per request |
|---|---|---|---|
| BM25 | 0.941 [0.923, 0.961] | 0.721 | 2 ms |
| Dense bge-small | 0.962 [0.947, 0.977] | 0.697 | 377 ms |
| Hybrid (BM25 + bge, RRF) | 0.952 [0.935, 0.968] | 0.739 | 376 ms |
| BM25 + re-rank | 0.976 [0.964, 0.986] | 0.835 | 114 ms |
| Hybrid + re-rank | 0.979 [0.968, 0.989] | 0.838 | 513 ms |

Paired differences on dev:
- hybrid + re-rank minus BM25 + re-rank: hit@5 +0.003 [+0.000, +0.0075]; only 2 of 666 queries differ. **Tied.**
- BM25 + re-rank minus BM25: hit@5 +0.035 [+0.018, +0.051]. **Re-ranking clearly helps**, so ADR 0011's condition is met.

## Test confirmation (1,332 claims, each configuration run once after the choice above)
| Configuration | Hit@5 | Hit@1 | Mean latency per request |
|---|---|---|---|
| BM25 | 0.930 [0.915, 0.944] | 0.701 | 2 ms |
| Dense bge-small | 0.947 [0.934, 0.959] | 0.665 | 408 ms |
| Hybrid | 0.947 [0.935, 0.960] | 0.724 | 387 ms |
| **BM25 + re-rank (default)** | **0.965 [0.956, 0.974]** | 0.806 | 125 ms |
| Hybrid + re-rank | 0.967 [0.957, 0.976] | 0.807 | 577 ms |

Paired differences on test:
- hybrid + re-rank minus BM25 + re-rank: +0.0015 [+0.000, +0.0038] (2 of 1,332 queries differ). Still tied.
- BM25 + re-rank minus BM25: +0.035 [+0.021, +0.049]. Still significant.

One dev observation did not hold: bge-small *with* its query instruction scored slightly below the plain model on dev (0.956 vs 0.962) but above it on test (0.955 vs 0.947). Both differences are within their intervals; the choice of hybrid encoder does not affect the default.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Hybrid + re-rank (the original plan) | Tied with BM25 + re-rank on dev at 4.5× the latency, because every passage must be embedded first. Kept as a one-setting option. |
| BM25 alone | 2 ms, but a significantly lower hit@5 (−0.035 on dev) and hit@1 (0.721 vs 0.835). |
| Dense or hybrid without re-ranking | Higher latency than BM25 + re-rank and lower hit@5 and hit@1. |
| Re-rank deeper than 20 | Not measured. BM25's hit@10 is already 0.973 on dev, so few gold sentences sit below rank 20. |

## Consequences
- About 0.1 s per request on a 4-core CPU for retrieval with one claim; the cross-encoder cost grows with the number of claims (20 pairs per claim).
- Only the cross-encoder model (about 90 MB) is needed by default; the bge model is downloaded only when a hybrid or dense ranker is chosen.
- **Known risk:** FEVER claims were written from their evidence sentences, which flatters keyword search. Real AI answers paraphrase more. The M8 error analysis must check retrieval failures on real answers, and switch the default to hybrid + re-rank if paraphrase misses show up. That switch is one setting.

## How I would explain this in an interview
I planned hybrid search plus re-ranking, then measured seven setups. Re-ranking was a clear win. Adding embeddings on top was not: a paired bootstrap showed hybrid + re-rank and BM25 + re-rank are tied, differing on 2 of 666 queries, and BM25 + re-rank is 4.5 times faster. So I shipped the simpler one, kept the other behind a setting, and wrote down the risk that my benchmark flatters keyword search.
