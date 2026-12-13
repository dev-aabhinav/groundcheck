# retrieval / test / dense-minilm

Date: 2026-12-13T12:11:04Z · 1332 queries · 52.6 passages per request on average · commit `627b604`

Command: `uv run python eval/run_retrieval_eval.py --ranker dense-minilm --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.655 [0.630, 0.679] |
| Hit@3 | 0.881 [0.863, 0.896] |
| Hit@5 | 0.938 [0.926, 0.951] |
| Hit@10 | 0.992 [0.988, 0.997] |
| Evidence recall@5 | 0.899 [0.885, 0.914] |
| Evidence recall@10 | 0.969 [0.961, 0.976] |
| MRR@10 | 0.777 [0.761, 0.794] |
| Latency per request, mean / p50 / p95 | 219.4 / 206.4 / 357.8 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
