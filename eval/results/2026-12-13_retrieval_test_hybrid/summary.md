# retrieval / test / hybrid

Date: 2026-12-13T12:33:59Z · 1332 queries · 52.6 passages per request on average · commit `208a97f`

Command: `uv run python eval/run_retrieval_eval.py --ranker hybrid --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.724 [0.700, 0.749] |
| Hit@3 | 0.901 [0.884, 0.917] |
| Hit@5 | 0.947 [0.935, 0.960] |
| Hit@10 | 0.988 [0.982, 0.993] |
| Evidence recall@5 | 0.918 [0.904, 0.932] |
| Evidence recall@10 | 0.971 [0.964, 0.978] |
| MRR@10 | 0.820 [0.803, 0.836] |
| Latency per request, mean / p50 / p95 | 387.0 / 362.3 / 614.3 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
