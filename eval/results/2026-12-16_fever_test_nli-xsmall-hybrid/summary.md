# fever / test / nli-xsmall-hybrid v1

Date: 2026-12-16T15:26:55Z · n = 2000 examples in 2000 groups · commit `ea4bb59`

Command: `uv run python eval/run_eval.py --dataset fever --split test --verifier nli-xsmall-hybrid --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.746 [0.725, 0.764] |
| Accuracy | 0.753 [0.734, 0.773] |
| Flag precision (not supported) | 0.962 [0.951, 0.972] |
| Flag recall (not supported) | 0.872 [0.854, 0.891] |
| ECE (lower is better) | 0.194 [0.177, 0.214] |
| Latency per claim, mean / p95 | 51.00 / 82.01 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.784 [0.757, 0.815] | 0.931 [0.913, 0.949] | 0.851 [0.832, 0.872] | 667 |
| contradicted | 0.715 [0.683, 0.747] | 0.776 [0.744, 0.807] | 0.744 [0.717, 0.768] | 665 |
| not_enough_info | 0.761 [0.722, 0.797] | 0.554 [0.512, 0.591] | 0.641 [0.604, 0.672] | 668 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
