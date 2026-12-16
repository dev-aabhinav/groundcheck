# attribution_bench / test / nli-xsmall

Date: 2026-12-16T13:00:34Z · n = 1610 citations in 438 groups · commit `a371b72`

Command: `uv run python eval/run_citation_eval.py --verifier nli-xsmall --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.668 [0.640, 0.695] |
| Accuracy | 0.673 [0.645, 0.701] |
| Support precision | 0.730 [0.685, 0.774] |
| Support recall | 0.550 [0.510, 0.590] |
| Flag precision (does not support) | 0.639 [0.597, 0.679] |
| Flag recall (does not support) | 0.796 [0.763, 0.828] |
| Citation precision, estimated | 0.377 [0.348, 0.406] |
| Citation precision, human | 0.500 [0.467, 0.537] |
| Latency per citation, mean / p95 | 118.1 / 269.4 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttributedQA | 230 | 0.804 | 0.804 | 0.513 |
| ExpertQA | 612 | 0.537 | 0.559 | 0.284 |
| LFQA | 168 | 0.753 | 0.762 | 0.310 |
| Stanford-GenSearch | 600 | 0.714 | 0.715 | 0.438 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
