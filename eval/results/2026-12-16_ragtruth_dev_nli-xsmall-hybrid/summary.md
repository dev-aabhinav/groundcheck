# ragtruth / dev / nli-xsmall-hybrid v1

Date: 2026-12-16T15:21:59Z · n = 991 examples in 150 groups · commit `ea4bb59`

Command: `uv run python eval/run_eval.py --dataset ragtruth --split dev --verifier nli-xsmall-hybrid`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.353 [0.318, 0.390] |
| Accuracy | 0.590 [0.547, 0.630] |
| Flag precision (not supported) | 0.206 [0.167, 0.247] |
| Flag recall (not supported) | 0.730 [0.610, 0.833] |
| ECE (lower is better) | 0.479 [0.441, 0.521] |
| Latency per claim, mean / p95 | 296.17 / 454.37 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.941 [0.905, 0.967] | 0.606 [0.560, 0.649] | 0.738 [0.699, 0.773] | 869 |
| contradicted | 0.121 [0.000, 0.286] | 0.069 [0.000, 0.156] | 0.088 [0.000, 0.188] | 58 |
| not_enough_info | 0.136 [0.104, 0.167] | 0.844 [0.746, 0.937] | 0.234 [0.184, 0.279] | 64 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
