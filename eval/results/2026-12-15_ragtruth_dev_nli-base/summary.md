# ragtruth / dev / nli-base v1

Date: 2026-12-15T10:07:13Z · n = 991 examples in 150 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split dev --verifier nli-base`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.353 [0.323, 0.382] |
| Accuracy | 0.627 [0.582, 0.671] |
| Flag precision (not supported) | 0.215 [0.169, 0.263] |
| Flag recall (not supported) | 0.664 [0.582, 0.739] |
| ECE (lower is better) | 0.387 [0.344, 0.430] |
| Latency per claim, mean / p95 | 234.02 / 349.25 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.933 [0.908, 0.955] | 0.659 [0.612, 0.704] | 0.773 [0.735, 0.805] | 869 |
| contradicted | 0.060 [0.000, 0.156] | 0.052 [0.000, 0.117] | 0.056 [0.000, 0.121] | 58 |
| not_enough_info | 0.138 [0.101, 0.173] | 0.703 [0.583, 0.821] | 0.230 [0.175, 0.282] | 64 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
