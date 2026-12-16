# fever / dev / nli-xsmall-hybrid v1

Date: 2026-12-16T15:21:05Z · n = 1000 examples in 1000 groups · commit `ea4bb59`

Command: `uv run python eval/run_eval.py --dataset fever --split dev --verifier nli-xsmall-hybrid`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 | 0.744 [0.717, 0.771] |
| Accuracy | 0.754 [0.727, 0.781] |
| Flag precision (not supported) | 0.964 [0.949, 0.978] |
| Flag recall (not supported) | 0.889 [0.865, 0.914] |
| ECE (lower is better) | 0.198 [0.176, 0.229] |
| Latency per claim, mean / p95 | 51.20 / 87.75 ms |
| Cost per 1,000 claims | $0.0000 |

| Label | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| supported | 0.808 [0.769, 0.849] | 0.934 [0.906, 0.958] | 0.867 [0.839, 0.893] | 334 |
| contradicted | 0.698 [0.653, 0.743] | 0.807 [0.762, 0.847] | 0.749 [0.712, 0.783] | 332 |
| not_enough_info | 0.757 [0.701, 0.812] | 0.521 [0.470, 0.577] | 0.617 [0.570, 0.664] | 334 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
