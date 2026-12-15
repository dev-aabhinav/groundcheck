# ragtruth / test / nli-small v1

Date: 2026-12-15T10:21:56Z · n = 2976 examples in 450 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split test --verifier nli-small --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.313 [0.296, 0.333] |
| Accuracy | 0.568 [0.547, 0.590] |
| Flag precision (not supported) | 0.145 [0.124, 0.168] |
| Flag recall (not supported) | 0.755 [0.696, 0.811] |
| ECE (lower is better) | 0.479 [0.460, 0.500] |
| Latency per claim, mean / p95 | 192.24 / 295.50 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.962 [0.950, 0.972] | 0.579 [0.557, 0.601] | 0.723 [0.705, 0.740] | 2719 |
| contradicted | 0.057 [0.019, 0.106] | 0.053 [0.018, 0.101] | 0.055 [0.019, 0.100] | 114 |
| not_enough_info | 0.090 [0.072, 0.110] | 0.776 [0.697, 0.845] | 0.161 [0.131, 0.193] | 143 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
