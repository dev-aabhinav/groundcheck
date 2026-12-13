# retrieval / dev / bm25

Date: 2026-12-13T11:45:17Z · 666 queries · 48.1 passages per request on average · commit `3baf3b8`

Command: `uv run python eval/run_retrieval_eval.py --ranker bm25 --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.721 [0.689, 0.755] |
| Hit@3 | 0.880 [0.853, 0.905] |
| Hit@5 | 0.941 [0.923, 0.961] |
| Hit@10 | 0.973 [0.959, 0.985] |
| Evidence recall@5 | 0.913 [0.893, 0.932] |
| Evidence recall@10 | 0.956 [0.942, 0.970] |
| MRR@10 | 0.809 [0.787, 0.834] |
| Latency per request, mean / p50 / p95 | 1.8 / 1.6 / 2.6 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
