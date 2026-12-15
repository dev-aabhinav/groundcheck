# fever / test / nli-base v1

Date: 2026-12-15T10:31:31Z · n = 2000 examples in 2000 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset fever --split test --verifier nli-base --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.697 [0.676, 0.717] |
| Accuracy | 0.713 [0.693, 0.733] |
| Flag precision (not supported) | 0.957 [0.945, 0.968] |
| Flag recall (not supported) | 0.824 [0.803, 0.844] |
| ECE (lower is better) | 0.241 [0.222, 0.262] |
| Latency per claim, mean / p95 | 49.11 / 75.93 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.725 [0.696, 0.754] | 0.927 [0.906, 0.946] | 0.813 [0.793, 0.834] | 667 |
| contradicted | 0.677 [0.644, 0.712] | 0.777 [0.743, 0.808] | 0.724 [0.696, 0.749] | 665 |
| not_enough_info | 0.760 [0.715, 0.801] | 0.436 [0.398, 0.474] | 0.554 [0.518, 0.589] | 668 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
