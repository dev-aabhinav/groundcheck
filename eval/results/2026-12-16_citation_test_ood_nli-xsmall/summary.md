# attribution_bench / test_ood / nli-xsmall

Date: 2026-12-16T13:08:21Z · n = 1686 citations in 1012 groups · commit `0bedd80`

Command: `uv run python eval/run_citation_eval.py --verifier nli-xsmall --split test_ood --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.752 [0.729, 0.774] |
| Accuracy | 0.753 [0.731, 0.775] |
| Support precision | 0.784 [0.748, 0.818] |
| Support recall | 0.698 [0.666, 0.729] |
| Flag precision (does not support) | 0.728 [0.697, 0.758] |
| Flag recall (does not support) | 0.808 [0.777, 0.838] |
| Citation precision, estimated | 0.445 [0.417, 0.473] |
| Citation precision, human | 0.500 [0.472, 0.528] |
| Latency per citation, mean / p95 | 97.3 / 239.1 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttrScore-GenSearch | 162 | 0.726 | 0.735 | 0.321 |
| BEGIN | 436 | 0.816 | 0.817 | 0.427 |
| HAGRID | 1088 | 0.730 | 0.730 | 0.471 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
