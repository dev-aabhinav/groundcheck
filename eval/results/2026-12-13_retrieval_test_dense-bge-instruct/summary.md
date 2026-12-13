# retrieval / test / dense-bge-instruct

Date: 2026-12-13T12:25:02Z · 1332 queries · 52.6 passages per request on average · commit `1acbce5`

Command: `uv run python eval/run_retrieval_eval.py --ranker dense-bge-instruct --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.729 [0.706, 0.754] |
| Hit@3 | 0.917 [0.902, 0.931] |
| Hit@5 | 0.955 [0.944, 0.966] |
| Hit@10 | 0.991 [0.986, 0.995] |
| Evidence recall@5 | 0.921 [0.908, 0.934] |
| Evidence recall@10 | 0.975 [0.967, 0.982] |
| MRR@10 | 0.827 [0.812, 0.844] |
| Latency per request, mean / p50 / p95 | 402.1 / 376.2 / 642.4 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
