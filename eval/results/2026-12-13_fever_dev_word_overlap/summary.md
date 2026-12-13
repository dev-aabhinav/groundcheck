# fever / dev / word_overlap v1

Date: 2026-12-13T10:28:44Z · n = 1000 examples in 1000 groups · commit `409d1c6`

Command: `uv run python eval/run_eval.py --dataset fever --split dev --verifier word_overlap`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.349 [0.326, 0.370] |
| Accuracy | 0.447 [0.417, 0.477] |
| Flag precision (not supported) | 0.918 [0.873, 0.954] |
| Flag recall (not supported) | 0.269 [0.239, 0.303] |
| ECE (lower is better) | 0.280 [0.251, 0.308] |
| Latency per claim, mean / p95 | 0.02 / 0.03 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.395 [0.362, 0.428] | 0.952 [0.926, 0.973] | 0.558 [0.523, 0.592] | 334 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 332 |
| not_enough_info | 0.662 [0.591, 0.723] | 0.386 [0.334, 0.436] | 0.488 [0.434, 0.536] | 334 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
