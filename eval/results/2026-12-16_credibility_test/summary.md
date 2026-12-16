# credibility / test / site-type rules

Date: 2026-12-16T12:59:49Z · n = 60 URLs · commit `65e90ff`

Command: `uv run python eval/run_credibility_eval.py --split test --confirm-test`

| Metric | Value [95% CI] |
|---|---|
| Accuracy (site type) | 0.783 [0.683, 0.883] |
| Macro-F1 over gold types | 0.580 [0.398, 0.805] |
| Coverage (rules name a type, not "other") | 0.233 [0.133, 0.350] |
| Precision when a type is named | 1.000 [1.000, 1.000] |
| Level accuracy (URL only: high / medium / low) | 0.850 [0.767, 0.933] |

| Type | Gold n | Predicted n | Precision | Recall |
|---|---|---|---|---|
| academic | 6 | 4 | 1.00 | 0.67 |
| blog | 6 | 2 | 1.00 | 0.33 |
| encyclopedia | 1 | 0 | – | 0.00 |
| news | 5 | 1 | 1.00 | 0.20 |
| official | 7 | 6 | 1.00 | 0.86 |
| other | 33 | 46 | 0.72 | 1.00 |
| social_media | 2 | 1 | 1.00 | 0.50 |

Errors (gold -> predicted):

- blog -> other: 4
- news -> other: 4
- academic -> other: 2
- encyclopedia -> other: 1
- official -> other: 1
- social_media -> other: 1
