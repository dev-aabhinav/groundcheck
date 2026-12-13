# Claim-extraction gold set

`gold.jsonl` holds 18 AI-written answers with hand-written atomic claims per
sentence: 6 per task type (QA, summary, data-to-text), 2 dev and 4 test each.

| Split | Answers | Sentences | Gold claims | Check-worthy sentences |
|---|---|---|---|---|
| dev | 6 | 53 | 103 | 45 |
| test | 12 | 96 | 190 | 78 |

**Source.** Answers come from RAGTruth (MIT licence, revision pinned in
`groundcheck/evaluation/sources.py`), upstream train split, quality "good",
excluding every answer already in `eval/splits/ragtruth_dev.jsonl`. They were
drawn by `eval/sample_extraction.py` (seed 13, stratified by task); run it with
`--check` to confirm the file still matches the seeded sample.

**Labels.** Written by a single annotator following `GUIDELINES.md`, before
any extractor was run on these answers. They have not been independently
reviewed, so there is no inter-annotator agreement figure: treat the scores
as indicative. The guidelines match the LLM extractor's prompt, so the set
measures agreement with this project's definition of a claim, not a
universal one.

**Format.** One JSON object per line:

```json
{"answer_id": "5874", "task": "Data2txt", "split": "dev", "answer": "...",
 "sentences": [{"start": 0, "end": 108, "claims": ["...", "..."]}]}
```

Scoring rules are in `groundcheck/evaluation/extraction.py` and ADR 0023.
