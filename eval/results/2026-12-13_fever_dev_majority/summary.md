# fever / dev / majority v1

Date: 2026-12-13T10:29:18Z · n = 1000 examples in 1000 groups · commit `44a44b9`

Command: `uv run python eval/run_eval.py --dataset fever --split dev --verifier majority`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.167 [0.156, 0.178] |
| Accuracy | 0.334 [0.305, 0.363] |
| Flag precision (not supported) | 0.000 [0.000, 0.000] |
| Flag recall (not supported) | 0.000 [0.000, 0.000] |
| ECE (lower is better) | 0.666 [0.637, 0.695] |
| Latency per claim, mean / p95 | 0.00 / 0.00 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.334 [0.305, 0.363] | 1.000 [1.000, 1.000] | 0.501 [0.467, 0.533] | 334 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 332 |
| not_enough_info | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 334 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
