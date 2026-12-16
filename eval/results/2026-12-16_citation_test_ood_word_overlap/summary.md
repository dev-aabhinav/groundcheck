# attribution_bench / test_ood / word_overlap

Date: 2026-12-16T13:08:19Z · n = 1686 citations in 1012 groups · commit `0bedd80`

Command: `uv run python eval/run_citation_eval.py --verifier word_overlap --split test_ood --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.788 [0.763, 0.811] |
| Accuracy | 0.793 [0.768, 0.815] |
| Support precision | 0.724 [0.692, 0.755] |
| Support recall | 0.947 [0.931, 0.962] |
| Flag precision (does not support) | 0.923 [0.898, 0.946] |
| Flag recall (does not support) | 0.639 [0.597, 0.677] |
| Citation precision, estimated | 0.654 [0.626, 0.680] |
| Citation precision, human | 0.500 [0.472, 0.528] |
| Latency per citation, mean / p95 | 0.0 / 0.1 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttrScore-GenSearch | 162 | 0.802 | 0.802 | 0.537 |
| BEGIN | 436 | 0.844 | 0.846 | 0.631 |
| HAGRID | 1088 | 0.763 | 0.770 | 0.680 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
