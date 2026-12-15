# ragtruth / test / nli-base v1

Date: 2026-12-15T10:33:13Z · n = 2976 examples in 450 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split test --verifier nli-base --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.335 [0.317, 0.352] |
| Accuracy | 0.660 [0.637, 0.681] |
| Flag precision (not supported) | 0.155 [0.128, 0.180] |
| Flag recall (not supported) | 0.603 [0.537, 0.668] |
| ECE (lower is better) | 0.339 [0.318, 0.360] |
| Latency per claim, mean / p95 | 237.22 / 356.93 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.948 [0.938, 0.959] | 0.688 [0.666, 0.711] | 0.798 [0.781, 0.813] | 2719 |
| contradicted | 0.036 [0.008, 0.073] | 0.035 [0.008, 0.070] | 0.035 [0.009, 0.070] | 114 |
| not_enough_info | 0.099 [0.076, 0.121] | 0.615 [0.527, 0.702] | 0.170 [0.134, 0.204] | 143 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
