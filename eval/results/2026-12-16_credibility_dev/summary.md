# credibility / dev / site-type rules

Date: 2026-12-16T12:59:48Z · n = 70 URLs · commit `65e90ff`

Command: `uv run python eval/run_credibility_eval.py --split dev`

| Metric | Value [95% CI] |
|---|---|
| Accuracy (site type) | 0.886 [0.800, 0.957] |
| Macro-F1 over gold types | 0.898 [0.767, 0.960] |
| Coverage (rules name a type, not "other") | 0.429 [0.314, 0.543] |
| Precision when a type is named | 1.000 [1.000, 1.000] |
| Level accuracy (URL only: high / medium / low) | 0.900 [0.828, 0.971] |

| Type | Gold n | Predicted n | Precision | Recall |
|---|---|---|---|---|
| academic | 11 | 8 | 1.00 | 0.73 |
| blog | 10 | 9 | 1.00 | 0.90 |
| encyclopedia | 1 | 1 | 1.00 | 1.00 |
| forum | 1 | 1 | 1.00 | 1.00 |
| news | 6 | 3 | 1.00 | 0.50 |
| official | 9 | 8 | 1.00 | 0.89 |
| other | 32 | 40 | 0.80 | 1.00 |

Errors (gold -> predicted):

- academic -> other: 3
- news -> other: 3
- blog -> other: 1
- official -> other: 1
