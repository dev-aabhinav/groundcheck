# 0024: Evaluate retrieval on FEVER claims against their gold pages plus distractor pages

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M3

## Context
Retrieval picks the passages the verifier will read; anything it misses can never be used as evidence. We need a recall measurement that matches the product's situation: a claim searched against the passages of a few sources (tens to hundreds of sentences), not against a web-scale index. We also need gold evidence at the sentence level, which RAGTruth does not provide.

## Decision
- **Queries:** the supported and contradicted claims already frozen in `fever_dev` (666) and `fever_test` (1,332). NOT ENOUGH INFO claims have no gold evidence and are excluded.
- **Sources per query:** every Wikipedia page holding a gold sentence, plus 4 pages drawn at random (seed 13) from the gold pages of other claims in the same split. On dev this gives about 42 one-sentence passages per request.
- **Pages:** the FEVER 2017 Wikipedia dump, BEIR copy (`BeIR/fever`, pinned revision and SHA-256). Gold sentences are located by their detokenised text, because that copy has no line numbers. Every gold sentence was found.
- **Passages:** one sentence each (our splitter), with the page title prepended for searching only.
- **Metrics:** hit@k (any gold sentence in the top k; **headline hit@5**, because the verifier reads the top 5), evidence recall@k, MRR@10, latency per request; 95% bootstrap over claim groups.
- **Selection rule:** choices (which embedding model, which configuration becomes the default) are made on dev by hit@5, with latency as the tie-breaker. Test is run once per configuration afterwards.

## Alternatives considered
| Option | Why rejected |
|---|---|
| The `fever/fever` parquet dump (has line numbers) | Truncated at about 3.7M of 5.4M pages (titles A to about "Pedro"); 252 of 666 dev queries lost their pages. It would have biased the benchmark by title. |
| Retrieval over all of Wikipedia (BEIR-FEVER style) | Measures web-scale search, not "find the sentence in the user's sources"; it needs an index we will never ship. |
| RAGTruth contexts | Realistic sources, but no gold evidence sentences, so recall cannot be computed. |
| Distractors chosen by similarity (hard negatives) | Choosing them with BM25 or an embedding model would bias the benchmark against that very method. Random pages plus the gold page's own sentences are neutral. |

## Consequences
- FEVER claims were written by annotators looking at the evidence sentence, so they share more words with it than real AI answers do. **This favours BM25**; keyword search may look better here than in production.
- Random distractor pages are mostly off-topic; the hard negatives are the other sentences of the gold page.
- Wikipedia intros only; English only.
- The 1.9 GB dump is downloaded once by `eval/prepare_retrieval.py`; only small derived page files (checksummed) are needed afterwards.

## How I would explain this in an interview
I built a retrieval test that looks like my product's real job: one claim, a handful of source pages, find the deciding sentence. The claims are the ones already frozen for verification, and the pages are the gold pages plus random distractors. I headline hit@5 because the verifier reads five passages. When the first data source silently dropped a third of my queries, I traced it to a truncated dump and switched sources rather than accept a biased benchmark.
