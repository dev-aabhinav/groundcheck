# extraction / test / rule_based v1

Date: 2026-12-13T11:23:46Z · 12 answers · 190 gold claims · 87 predicted claims · commit `89bd624`

Command: `uv run python eval/run_extraction_eval.py --extractor rule_based --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Claim recall (gold claims covered) | 0.689 [0.557, 0.796] |
| Claim precision (predictions covering a gold claim) | 0.667 [0.569, 0.767] |
| Gold claims per matched prediction (1 = atomic) | 2.259 [1.965, 2.619] |
| Check-worthy sentence precision | 0.897 [0.830, 0.961] |
| Check-worthy sentence recall | 1.000 [1.000, 1.000] |

Cost: $0.0000 · fallbacks: 0 · wall time: 0.00 s

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
