# fever / test / nli-xsmall v1

Date: 2026-12-15T10:11:07Z · n = 2000 examples in 2000 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset fever --split test --verifier nli-xsmall --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.746 [0.725, 0.764] |
| Accuracy | 0.753 [0.734, 0.773] |
| Flag precision (not supported) | 0.962 [0.951, 0.972] |
| Flag recall (not supported) | 0.873 [0.856, 0.893] |
| ECE (lower is better) | 0.195 [0.177, 0.214] |
| Latency per claim, mean / p95 | 23.14 / 34.56 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.786 [0.758, 0.818] | 0.931 [0.913, 0.949] | 0.852 [0.833, 0.873] | 667 |
| contradicted | 0.715 [0.683, 0.747] | 0.776 [0.744, 0.807] | 0.744 [0.717, 0.768] | 665 |
| not_enough_info | 0.758 [0.718, 0.794] | 0.554 [0.512, 0.591] | 0.640 [0.603, 0.671] | 668 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
