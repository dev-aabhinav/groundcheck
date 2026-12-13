# retrieval / test / dense-bge

Date: 2026-12-13T12:15:57Z · 1332 queries · 52.6 passages per request on average · commit `f3af9b8`

Command: `uv run python eval/run_retrieval_eval.py --ranker dense-bge --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.665 [0.640, 0.691] |
| Hit@3 | 0.896 [0.880, 0.912] |
| Hit@5 | 0.947 [0.934, 0.959] |
| Hit@10 | 0.987 [0.980, 0.993] |
| Evidence recall@5 | 0.909 [0.895, 0.922] |
| Evidence recall@10 | 0.967 [0.958, 0.975] |
| MRR@10 | 0.785 [0.767, 0.802] |
| Latency per request, mean / p50 / p95 | 407.9 / 380.8 / 658.0 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
