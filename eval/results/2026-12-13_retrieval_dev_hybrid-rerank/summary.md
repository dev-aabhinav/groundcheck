# retrieval / dev / hybrid-rerank

Date: 2026-12-13T12:00:44Z · 666 queries · 48.1 passages per request on average · commit `4d3b514`

Command: `uv run python eval/run_retrieval_eval.py --ranker hybrid-rerank --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.838 [0.808, 0.868] |
| Hit@3 | 0.943 [0.923, 0.961] |
| Hit@5 | 0.979 [0.968, 0.989] |
| Hit@10 | 0.991 [0.983, 0.997] |
| Evidence recall@5 | 0.946 [0.931, 0.959] |
| Evidence recall@10 | 0.975 [0.964, 0.984] |
| MRR@10 | 0.897 [0.878, 0.917] |
| Latency per request, mean / p50 / p95 | 512.6 / 477.8 / 792.5 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
