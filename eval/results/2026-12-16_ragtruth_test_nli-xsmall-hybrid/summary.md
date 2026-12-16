# ragtruth / test / nli-xsmall-hybrid v1

Date: 2026-12-16T15:28:40Z · n = 2976 examples in 450 groups · commit `ea4bb59`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split test --verifier nli-xsmall-hybrid --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.347 [0.324, 0.373] |
| Accuracy | 0.614 [0.590, 0.636] |
| Flag precision (not supported) | 0.162 [0.139, 0.186] |
| Flag recall (not supported) | 0.763 [0.707, 0.819] |
| ECE (lower is better) | 0.452 [0.427, 0.477] |
| Latency per claim, mean / p95 | 285.24 / 433.97 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.965 [0.956, 0.974] | 0.626 [0.601, 0.650] | 0.760 [0.741, 0.777] | 2719 |
| contradicted | 0.130 [0.056, 0.221] | 0.088 [0.038, 0.144] | 0.105 [0.046, 0.170] | 114 |
| not_enough_info | 0.100 [0.081, 0.120] | 0.790 [0.711, 0.868] | 0.177 [0.146, 0.209] | 143 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
