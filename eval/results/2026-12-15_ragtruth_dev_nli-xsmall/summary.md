# ragtruth / dev / nli-xsmall v1

Date: 2026-12-15T09:59:42Z · n = 991 examples in 150 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split dev --verifier nli-xsmall`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.317 [0.283, 0.354] |
| Accuracy | 0.509 [0.471, 0.544] |
| Flag precision (not supported) | 0.185 [0.146, 0.225] |
| Flag recall (not supported) | 0.787 [0.705, 0.862] |
| ECE (lower is better) | 0.548 [0.516, 0.582] |
| Latency per claim, mean / p95 | 180.35 / 270.25 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.945 [0.916, 0.969] | 0.512 [0.471, 0.552] | 0.664 [0.627, 0.698] | 869 |
| contradicted | 0.121 [0.000, 0.286] | 0.069 [0.000, 0.156] | 0.088 [0.000, 0.188] | 58 |
| not_enough_info | 0.113 [0.084, 0.140] | 0.859 [0.754, 0.952] | 0.200 [0.153, 0.241] | 64 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
