# fever / dev / nli-small v1

Date: 2026-12-15T10:02:43Z · n = 1000 examples in 1000 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset fever --split dev --verifier nli-small`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.696 [0.666, 0.721] |
| Accuracy | 0.713 [0.683, 0.740] |
| Flag precision (not supported) | 0.961 [0.944, 0.976] |
| Flag recall (not supported) | 0.860 [0.835, 0.886] |
| ECE (lower is better) | 0.246 [0.222, 0.276] |
| Latency per claim, mean / p95 | 22.78 / 36.45 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.770 [0.730, 0.811] | 0.931 [0.900, 0.957] | 0.843 [0.813, 0.870] | 334 |
| contradicted | 0.642 [0.591, 0.688] | 0.789 [0.743, 0.830] | 0.708 [0.669, 0.744] | 332 |
| not_enough_info | 0.745 [0.682, 0.803] | 0.419 [0.368, 0.470] | 0.536 [0.484, 0.583] | 334 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
