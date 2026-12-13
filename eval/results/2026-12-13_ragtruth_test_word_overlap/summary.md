# ragtruth / test / word_overlap v1

Date: 2026-12-13T10:28:47Z · n = 2976 examples in 450 groups · commit `409d1c6`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split test --verifier word_overlap --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.333 [0.318, 0.348] |
| Accuracy | 0.703 [0.676, 0.729] |
| Flag precision (not supported) | 0.156 [0.130, 0.185] |
| Flag recall (not supported) | 0.514 [0.448, 0.580] |
| ECE (lower is better) | 0.111 [0.088, 0.134] |
| Latency per claim, mean / p95 | 0.08 / 0.17 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.941 [0.930, 0.952] | 0.738 [0.710, 0.765] | 0.827 [0.808, 0.845] | 2719 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 114 |
| not_enough_info | 0.101 [0.077, 0.125] | 0.594 [0.508, 0.686] | 0.172 [0.134, 0.210] | 143 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
