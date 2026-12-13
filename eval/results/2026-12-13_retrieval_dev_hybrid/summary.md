# retrieval / dev / hybrid

Date: 2026-12-13T11:56:32Z · 666 queries · 48.1 passages per request on average · commit `1541dd5`

Command: `uv run python eval/run_retrieval_eval.py --ranker hybrid --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.739 [0.704, 0.773] |
| Hit@3 | 0.898 [0.872, 0.922] |
| Hit@5 | 0.952 [0.935, 0.968] |
| Hit@10 | 0.988 [0.979, 0.995] |
| Evidence recall@5 | 0.922 [0.904, 0.940] |
| Evidence recall@10 | 0.976 [0.965, 0.985] |
| MRR@10 | 0.830 [0.807, 0.854] |
| Latency per request, mean / p50 / p95 | 375.9 / 344.7 / 641.0 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
