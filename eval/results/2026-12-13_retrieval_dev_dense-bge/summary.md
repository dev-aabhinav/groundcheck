# retrieval / dev / dense-bge

Date: 2026-12-13T11:47:28Z · 666 queries · 48.1 passages per request on average · commit `3baf3b8`

Command: `uv run python eval/run_retrieval_eval.py --ranker dense-bge --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.697 [0.664, 0.731] |
| Hit@3 | 0.899 [0.875, 0.923] |
| Hit@5 | 0.962 [0.947, 0.977] |
| Hit@10 | 0.989 [0.982, 0.995] |
| Evidence recall@5 | 0.927 [0.910, 0.943] |
| Evidence recall@10 | 0.972 [0.960, 0.981] |
| MRR@10 | 0.807 [0.784, 0.830] |
| Latency per request, mean / p50 / p95 | 376.9 / 338.2 / 673.9 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
