# ragtruth / dev / word_overlap v1

Date: 2026-12-13T10:28:45Z · n = 991 examples in 150 groups · commit `409d1c6`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split dev --verifier word_overlap`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.355 [0.330, 0.381] |
| Accuracy | 0.693 [0.643, 0.740] |
| Flag precision (not supported) | 0.244 [0.195, 0.297] |
| Flag recall (not supported) | 0.598 [0.497, 0.692] |
| ECE (lower is better) | 0.126 [0.087, 0.169] |
| Latency per claim, mean / p95 | 0.08 / 0.17 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.929 [0.899, 0.951] | 0.740 [0.691, 0.787] | 0.824 [0.788, 0.857] | 869 |
| contradicted | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 58 |
| not_enough_info | 0.147 [0.103, 0.189] | 0.688 [0.558, 0.808] | 0.242 [0.177, 0.302] | 64 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
