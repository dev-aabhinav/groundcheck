# retrieval / test / bm25

Date: 2026-12-13T12:08:13Z · 1332 queries · 52.6 passages per request on average · commit `d7b7866`

Command: `uv run python eval/run_retrieval_eval.py --ranker bm25 --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.701 [0.676, 0.726] |
| Hit@3 | 0.872 [0.853, 0.890] |
| Hit@5 | 0.930 [0.915, 0.944] |
| Hit@10 | 0.975 [0.967, 0.984] |
| Evidence recall@5 | 0.898 [0.883, 0.913] |
| Evidence recall@10 | 0.958 [0.948, 0.968] |
| MRR@10 | 0.798 [0.779, 0.816] |
| Latency per request, mean / p50 / p95 | 1.7 / 1.7 / 2.6 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
