# Error analysis: default verifier on RAGTruth dev

Verifier `nli-xsmall` (nli-deberta-v3-xsmall-int8, joined premise). Commit `1cf46ff`, dirty False. Dev only; the test split was not opened.

Missed supported claims (gold supported, predicted not supported), sorted by rule:

| Subset | Claims | Gold supported | Missed | single_passage_supports | junk_passages | other |
|---|---|---|---|---|---|---|
| Data2txt | 441 | 358 | 221 | 1 | 93 | 127 |
| QA | 280 | 263 | 110 | 19 | 0 | 91 |
| Summary | 270 | 248 | 93 | 24 | 0 | 69 |
| all | 991 | 869 | 424 | 44 | 93 | 287 |

single_passage_supports: one selected passage alone gets P(entailment) >= 0.5 from the same model. junk_passages: at least half the selected passages have fewer than two real words. other: the rest.

Hand labels for a random sample of 30 'other' misses (developer's judgement, see `eval/error_analysis/ragtruth_dev_sample.json`):

| Hand label | Count |
|---|---|
| evidence_not_selected | 1 |
| label_questionable | 2 |
| list_fragment | 1 |
| meta_statement | 5 |
| multi_passage_inference | 10 |
| paraphrase | 3 |
| structured_source | 4 |
| summary_or_judgement | 4 |
