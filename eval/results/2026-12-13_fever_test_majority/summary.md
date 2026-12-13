# fever / test / majority v1

Date: 2026-12-13T10:29:19Z · n = 2000 examples in 2000 groups · commit `44a44b9`

Command: `uv run python eval/run_eval.py --dataset fever --split test --verifier majority --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.167 [0.159, 0.174] |
| Accuracy | 0.334 [0.313, 0.353] |
| Flag precision (not supported) | 0.000 [0.000, 0.000] |
| Flag recall (not supported) | 0.000 [0.000, 0.000] |
| ECE (lower is better) | 0.666 [0.647, 0.687] |
| Latency per claim, mean / p95 | 0.00 / 0.00 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.334 [0.313, 0.353] | 1.000 [1.000, 1.000] | 0.500 [0.477, 0.522] | 667 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 665 |
| not_enough_info | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 668 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
