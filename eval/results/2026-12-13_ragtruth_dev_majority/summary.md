# ragtruth / dev / majority v1

Date: 2026-12-13T10:29:20Z · n = 991 examples in 150 groups · commit `44a44b9`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split dev --verifier majority`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.311 [0.306, 0.316] |
| Accuracy | 0.877 [0.848, 0.904] |
| Flag precision (not supported) | 0.000 [0.000, 0.000] |
| Flag recall (not supported) | 0.000 [0.000, 0.000] |
| ECE (lower is better) | 0.123 [0.096, 0.152] |
| Latency per claim, mean / p95 | 0.00 / 0.00 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.877 [0.848, 0.904] | 1.000 [1.000, 1.000] | 0.934 [0.918, 0.949] | 869 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 58 |
| not_enough_info | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 64 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
