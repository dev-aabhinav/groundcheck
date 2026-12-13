# retrieval / dev / dense-minilm

Date: 2026-12-13T11:45:19Z · 666 queries · 48.1 passages per request on average · commit `3baf3b8`

Command: `uv run python eval/run_retrieval_eval.py --ranker dense-minilm --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.668 [0.635, 0.703] |
| Hit@3 | 0.868 [0.841, 0.893] |
| Hit@5 | 0.943 [0.925, 0.961] |
| Hit@10 | 0.989 [0.982, 0.995] |
| Evidence recall@5 | 0.908 [0.889, 0.927] |
| Evidence recall@10 | 0.970 [0.959, 0.981] |
| MRR@10 | 0.780 [0.757, 0.804] |
| Latency per request, mean / p50 / p95 | 193.0 / 178.4 / 319.6 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
