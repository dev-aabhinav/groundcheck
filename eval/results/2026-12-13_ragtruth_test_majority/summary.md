# ragtruth / test / majority v1

Date: 2026-12-13T10:29:20Z · n = 2976 examples in 450 groups · commit `44a44b9`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split test --verifier majority --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.318 [0.316, 0.320] |
| Accuracy | 0.914 [0.900, 0.926] |
| Flag precision (not supported) | 0.000 [0.000, 0.000] |
| Flag recall (not supported) | 0.000 [0.000, 0.000] |
| ECE (lower is better) | 0.086 [0.074, 0.100] |
| Latency per claim, mean / p95 | 0.00 / 0.00 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.914 [0.900, 0.926] | 1.000 [1.000, 1.000] | 0.955 [0.948, 0.961] | 2719 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 114 |
| not_enough_info | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 143 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
