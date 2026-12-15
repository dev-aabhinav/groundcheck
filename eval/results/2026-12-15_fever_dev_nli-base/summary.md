# fever / dev / nli-base v1

Date: 2026-12-15T10:06:21Z · n = 1000 examples in 1000 groups · commit `5801959`

Command: `uv run python eval/run_eval.py --dataset fever --split dev --verifier nli-base`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.724 [0.698, 0.753] |
| Accuracy | 0.741 [0.714, 0.768] |
| Flag precision (not supported) | 0.964 [0.948, 0.978] |
| Flag recall (not supported) | 0.835 [0.805, 0.863] |
| ECE (lower is better) | 0.230 [0.206, 0.256] |
| Latency per claim, mean / p95 | 48.98 / 77.56 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.740 [0.696, 0.781] | 0.937 [0.909, 0.961] | 0.827 [0.796, 0.856] | 334 |
| contradicted | 0.702 [0.659, 0.749] | 0.837 [0.797, 0.874] | 0.764 [0.730, 0.798] | 332 |
| not_enough_info | 0.829 [0.768, 0.880] | 0.449 [0.398, 0.505] | 0.583 [0.534, 0.634] | 334 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
