# retrieval / dev / bm25-rerank

Date: 2026-12-13T12:06:27Z · 666 queries · 48.1 passages per request on average · commit `8228228`

Command: `uv run python eval/run_retrieval_eval.py --ranker bm25-rerank --split dev`

| Metric | Value [95% CI] |
|---|---|
| Hit@1 | 0.835 [0.805, 0.865] |
| Hit@3 | 0.940 [0.920, 0.958] |
| Hit@5 | 0.976 [0.964, 0.986] |
| Hit@10 | 0.988 [0.979, 0.995] |
| Evidence recall@5 | 0.943 [0.927, 0.957] |
| Evidence recall@10 | 0.972 [0.960, 0.982] |
| MRR@10 | 0.894 [0.874, 0.915] |
| Latency per request, mean / p50 / p95 | 114.0 / 104.7 / 186.6 ms |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
