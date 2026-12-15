# fever / test / nli-small v1

Date: 2026-12-15T10:21:07Z · n = 2000 examples in 2000 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset fever --split test --verifier nli-small --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.684 [0.664, 0.706] |
| Accuracy | 0.703 [0.684, 0.725] |
| Flag precision (not supported) | 0.962 [0.950, 0.973] |
| Flag recall (not supported) | 0.838 [0.818, 0.859] |
| ECE (lower is better) | 0.247 [0.228, 0.268] |
| Latency per claim, mean / p95 | 23.51 / 36.54 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.743 [0.713, 0.774] | 0.934 [0.914, 0.953] | 0.827 [0.806, 0.849] | 667 |
| contradicted | 0.639 [0.606, 0.673] | 0.771 [0.740, 0.804] | 0.699 [0.672, 0.728] | 665 |
| not_enough_info | 0.754 [0.705, 0.798] | 0.404 [0.366, 0.442] | 0.526 [0.487, 0.563] | 668 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
