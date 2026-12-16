# attribution_bench / dev / nli-xsmall

Date: 2026-12-16T12:54:47Z · n = 1198 citations in 331 groups · commit `27b6edd`

Command: `uv run python eval/run_citation_eval.py --verifier nli-xsmall --split dev`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.665 [0.634, 0.693] |
| Accuracy | 0.668 [0.637, 0.696] |
| Support precision | 0.708 [0.653, 0.760] |
| Support recall | 0.571 [0.525, 0.618] |
| Flag precision (does not support) | 0.641 [0.593, 0.689] |
| Flag recall (does not support) | 0.765 [0.725, 0.802] |
| Citation precision, estimated | 0.403 [0.372, 0.437] |
| Citation precision, human | 0.500 [0.455, 0.541] |
| Latency per citation, mean / p95 | 111.9 / 237.3 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttributedQA | 74 | 0.646 | 0.649 | 0.419 |
| ExpertQA | 470 | 0.527 | 0.540 | 0.330 |
| LFQA | 110 | 0.693 | 0.700 | 0.345 |
| Stanford-GenSearch | 544 | 0.774 | 0.774 | 0.476 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
