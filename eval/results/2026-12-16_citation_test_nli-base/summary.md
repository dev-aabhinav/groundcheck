# attribution_bench / test / nli-base

Date: 2026-12-16T13:03:46Z · n = 1610 citations in 438 groups · commit `0bedd80`

Command: `uv run python eval/run_citation_eval.py --verifier nli-base --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.654 [0.624, 0.682] |
| Accuracy | 0.655 [0.626, 0.684] |
| Support precision | 0.636 [0.592, 0.678] |
| Support recall | 0.727 [0.690, 0.760] |
| Flag precision (does not support) | 0.681 [0.634, 0.723] |
| Flag recall (does not support) | 0.584 [0.538, 0.630] |
| Citation precision, estimated | 0.571 [0.540, 0.603] |
| Citation precision, human | 0.500 [0.467, 0.537] |
| Latency per citation, mean / p95 | 168.3 / 339.6 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttributedQA | 230 | 0.798 | 0.800 | 0.604 |
| ExpertQA | 612 | 0.532 | 0.541 | 0.636 |
| LFQA | 168 | 0.714 | 0.714 | 0.464 |
| Stanford-GenSearch | 600 | 0.700 | 0.700 | 0.523 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
