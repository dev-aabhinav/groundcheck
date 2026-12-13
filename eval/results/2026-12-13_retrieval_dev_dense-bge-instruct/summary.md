# retrieval / dev / dense-bge-instruct

Date: 2026-12-13T11:51:41Z · 666 queries · 48.1 passages per request on average · commit `3baf3b8`

Command: `uv run python eval/run_retrieval_eval.py --ranker dense-bge-instruct --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.733 [0.700, 0.764] |
| Hit@3 | 0.919 [0.898, 0.940] |
| Hit@5 | 0.956 [0.941, 0.972] |
| Hit@10 | 0.988 [0.979, 0.995] |
| Evidence recall@5 | 0.926 [0.909, 0.944] |
| Evidence recall@10 | 0.973 [0.962, 0.983] |
| MRR@10 | 0.831 [0.810, 0.853] |
| Latency per request, mean / p50 / p95 | 401.9 / 362.2 / 714.1 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
