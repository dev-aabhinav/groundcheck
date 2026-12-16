# attribution_bench / dev / word_overlap

Date: 2026-12-16T12:54:45Z · n = 1198 citations in 331 groups · commit `27b6edd`

Command: `uv run python eval/run_citation_eval.py --verifier word_overlap --split dev`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.620 [0.585, 0.654] |
| Accuracy | 0.628 [0.593, 0.663] |
| Support precision | 0.599 [0.547, 0.651] |
| Support recall | 0.773 [0.733, 0.815] |
| Flag precision (does not support) | 0.680 [0.620, 0.738] |
| Flag recall (does not support) | 0.482 [0.434, 0.533] |
| Citation precision, estimated | 0.645 [0.614, 0.677] |
| Citation precision, human | 0.500 [0.455, 0.541] |
| Latency per citation, mean / p95 | 0.1 / 0.2 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttributedQA | 74 | 0.607 | 0.649 | 0.824 |
| ExpertQA | 470 | 0.537 | 0.543 | 0.613 |
| LFQA | 110 | 0.756 | 0.764 | 0.682 |
| Stanford-GenSearch | 544 | 0.664 | 0.671 | 0.642 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
