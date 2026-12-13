# retrieval / test / hybrid-rerank

Date: 2026-12-13T12:42:36Z · 1332 queries · 52.6 passages per request on average · commit `f43e754`

Command: `uv run python eval/run_retrieval_eval.py --ranker hybrid-rerank --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.807 [0.785, 0.828] |
| Hit@3 | 0.941 [0.928, 0.953] |
| Hit@5 | 0.967 [0.957, 0.976] |
| Hit@10 | 0.995 [0.991, 0.998] |
| Evidence recall@5 | 0.933 [0.922, 0.945] |
| Evidence recall@10 | 0.977 [0.971, 0.984] |
| MRR@10 | 0.878 [0.863, 0.892] |
| Latency per request, mean / p50 / p95 | 577.4 / 542.4 / 868.1 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
