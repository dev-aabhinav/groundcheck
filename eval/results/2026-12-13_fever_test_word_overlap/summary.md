# fever / test / word_overlap v1

Date: 2026-12-13T10:28:46Z · n = 2000 examples in 2000 groups · commit `409d1c6`

Command: `uv run python eval/run_eval.py --dataset fever --split test --verifier word_overlap --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.332 [0.316, 0.350] |
| Accuracy | 0.432 [0.410, 0.455] |
| Flag precision (not supported) | 0.908 [0.878, 0.934] |
| Flag recall (not supported) | 0.259 [0.235, 0.282] |
| ECE (lower is better) | 0.289 [0.268, 0.309] |
| Latency per claim, mean / p95 | 0.01 / 0.02 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.390 [0.367, 0.413] | 0.948 [0.929, 0.963] | 0.553 [0.527, 0.577] | 667 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 665 |
| not_enough_info | 0.613 [0.563, 0.661] | 0.349 [0.312, 0.389] | 0.445 [0.406, 0.483] | 668 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
