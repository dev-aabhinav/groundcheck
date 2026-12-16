# attribution_bench / test_ood / nli-base

Date: 2026-12-16T13:11:07Z · n = 1686 citations in 1012 groups · commit `13a913d`

Command: `uv run python eval/run_citation_eval.py --verifier nli-base --split test_ood --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.760 [0.738, 0.783] |
| Accuracy | 0.761 [0.739, 0.784] |
| Support precision | 0.728 [0.693, 0.762] |
| Support recall | 0.833 [0.807, 0.857] |
| Flag precision (does not support) | 0.805 [0.776, 0.834] |
| Flag recall (does not support) | 0.689 [0.654, 0.726] |
| Citation precision, estimated | 0.572 [0.545, 0.598] |
| Citation precision, human | 0.500 [0.472, 0.528] |
| Latency per citation, mean / p95 | 153.6 / 343.4 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttrScore-GenSearch | 162 | 0.752 | 0.753 | 0.426 |
| BEGIN | 436 | 0.835 | 0.835 | 0.537 |
| HAGRID | 1088 | 0.729 | 0.733 | 0.608 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
