# ragtruth / dev / nli-small v1

Date: 2026-12-15T10:03:08Z · n = 991 examples in 150 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split dev --verifier nli-small`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.337 [0.305, 0.372] |
| Accuracy | 0.557 [0.516, 0.595] |
| Flag precision (not supported) | 0.214 [0.171, 0.261] |
| Flag recall (not supported) | 0.836 [0.779, 0.887] |
| ECE (lower is better) | 0.499 [0.463, 0.537] |
| Latency per claim, mean / p95 | 192.58 / 296.46 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.961 [0.943, 0.977] | 0.568 [0.526, 0.612] | 0.714 [0.679, 0.749] | 869 |
| contradicted | 0.100 [0.022, 0.226] | 0.069 [0.014, 0.149] | 0.082 [0.018, 0.163] | 58 |
| not_enough_info | 0.124 [0.092, 0.152] | 0.844 [0.750, 0.929] | 0.216 [0.166, 0.257] | 64 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
