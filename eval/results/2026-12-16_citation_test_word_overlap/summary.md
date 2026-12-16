# attribution_bench / test / word_overlap

Date: 2026-12-16T13:00:32Z · n = 1610 citations in 438 groups · commit `a371b72`

Command: `uv run python eval/run_citation_eval.py --verifier word_overlap --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Macro-F1 (supports / does not) | 0.636 [0.608, 0.663] |
| Accuracy | 0.644 [0.616, 0.670] |
| Support precision | 0.611 [0.573, 0.647] |
| Support recall | 0.793 [0.758, 0.829] |
| Flag precision (does not support) | 0.705 [0.656, 0.752] |
| Flag recall (does not support) | 0.496 [0.452, 0.540] |
| Citation precision, estimated | 0.648 [0.616, 0.681] |
| Citation precision, human | 0.500 [0.467, 0.537] |
| Latency per citation, mean / p95 | 0.1 / 0.3 ms |

| Source dataset | n | Macro-F1 | Accuracy | Estimated citation precision |
|---|---|---|---|---|
| AttributedQA | 230 | 0.565 | 0.622 | 0.861 |
| ExpertQA | 612 | 0.568 | 0.575 | 0.627 |
| LFQA | 168 | 0.777 | 0.780 | 0.601 |
| Stanford-GenSearch | 600 | 0.682 | 0.685 | 0.602 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 CPUs
