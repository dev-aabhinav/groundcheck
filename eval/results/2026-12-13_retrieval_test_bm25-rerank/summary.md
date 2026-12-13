# retrieval / test / bm25-rerank

Date: 2026-12-13T12:08:17Z · 1332 queries · 52.6 passages per request on average · commit `627b604`

Command: `uv run python eval/run_retrieval_eval.py --ranker bm25-rerank --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.806 [0.784, 0.828] |
| Hit@3 | 0.939 [0.926, 0.952] |
| Hit@5 | 0.965 [0.956, 0.974] |
| Hit@10 | 0.993 [0.989, 0.997] |
| Evidence recall@5 | 0.931 [0.919, 0.943] |
| Evidence recall@10 | 0.975 [0.968, 0.982] |
| MRR@10 | 0.877 [0.862, 0.891] |
| Latency per request, mean / p50 / p95 | 124.6 / 114.7 / 195.2 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
