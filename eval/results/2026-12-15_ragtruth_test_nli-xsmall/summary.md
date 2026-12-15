# ragtruth / test / nli-xsmall v1

Date: 2026-12-15T10:11:56Z · n = 2976 examples in 450 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split test --verifier nli-xsmall --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.321 [0.299, 0.347] |
| Accuracy | 0.546 [0.523, 0.568] |
| Flag precision (not supported) | 0.144 [0.123, 0.166] |
| Flag recall (not supported) | 0.798 [0.747, 0.849] |
| ECE (lower is better) | 0.527 [0.506, 0.550] |
| Latency per claim, mean / p95 | 184.31 / 287.85 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.966 [0.957, 0.976] | 0.551 [0.528, 0.574] | 0.702 [0.682, 0.721] | 2719 |
| contradicted | 0.125 [0.055, 0.214] | 0.088 [0.038, 0.144] | 0.103 [0.045, 0.165] | 114 |
| not_enough_info | 0.088 [0.071, 0.106] | 0.825 [0.756, 0.886] | 0.158 [0.130, 0.188] | 143 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
