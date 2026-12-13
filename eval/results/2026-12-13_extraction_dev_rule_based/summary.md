# extraction / dev / rule_based v1

Date: 2026-12-13T11:23:46Z · 6 answers · 103 gold claims · 47 predicted claims · commit `89bd624`

Command: `uv run python eval/run_extraction_eval.py --extractor rule_based --split dev`

| Metric | Value [95% CI] |
|---|---|
| Claim recall (gold claims covered) | 0.466 [0.312, 0.735] |
| Claim precision (predictions covering a gold claim) | 0.511 [0.333, 0.784] |
| Gold claims per matched prediction (1 = atomic) | 2.000 [1.464, 2.786] |
| Check-worthy sentence precision | 0.957 [0.920, 1.000] |
| Check-worthy sentence recall | 1.000 [1.000, 1.000] |

Cost: $0.0000 · fallbacks: 0 · wall time: 0.00 s

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
