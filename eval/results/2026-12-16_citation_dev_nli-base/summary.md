# attribution_bench / dev / nli-base

Date: 2026-12-16T12:57:10Z · n = 1198 citations in 331 groups · commit `27b6edd`

Command: `uv run python eval/run_citation_eval.py --verifier nli-base --split dev`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.681 [0.648, 0.714] |
| Accuracy | 0.684 [0.652, 0.716] |
| Support precision | 0.658 [0.608, 0.707] |
| Support recall | 0.766 [0.729, 0.800] |
| Flag precision (does not support) | 0.720 [0.675, 0.766] |
| Flag recall (does not support) | 0.601 [0.545, 0.652] |
| Citation precision, estimated | 0.583 [0.542, 0.620] |
| Citation precision, human | 0.500 [0.455, 0.541] |
| Latency per citation, mean / p95 | 167.7 / 336.7 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttributedQA | 74 | 0.728 | 0.730 | 0.419 |
| ExpertQA | 470 | 0.570 | 0.585 | 0.685 |
| LFQA | 110 | 0.809 | 0.809 | 0.491 |
| Stanford-GenSearch | 544 | 0.737 | 0.737 | 0.535 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
