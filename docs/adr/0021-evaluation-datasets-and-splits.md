# 0021: FEVER (gold evidence) and RAGTruth as evaluation datasets, with frozen manifests

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M1

## Context
Verifiers must be measured on human-labelled data that matches our question ("does this evidence support this claim?"), with licences that allow use, and with dev/test splits that stay fixed so results are comparable across milestones.

## Decision
- **FEVER, gold-evidence version** (`copenlu/fever_gold_evidence`, CC BY-SA 3.0): every claim comes with evidence text, including NOT ENOUGH INFO claims (retrieved sentences), so it tests the verifier in isolation. Dev = 1,000 claims from its `valid` file, test = 2,000 claims from its `test` file, stratified by label, seed 13, one row per original claim, claims seen in FEVER train removed.
- **RAGTruth** (MIT): real LLM answers with annotated hallucination spans, mapped to sentence labels (Conflict → contradicted, Baseless → not enough info, otherwise supported). Dev = 50 responses per task from its train split, test = 150 responses per task from its test split.
- Raw files are pinned by revision and SHA-256. The chosen examples are frozen in committed manifests (`eval/splits/`); loaders re-derive each label from raw data and fail if it disagrees with the manifest.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Original FEVER + Wikipedia dump | Needs a 1.7 GB dump and our own evidence lookup; NOT ENOUGH INFO claims have no evidence at all. The gold-evidence version packages exactly what we need. |
| VitaminC | Good contrastive claim–evidence pairs, but mostly Wikipedia revisions like FEVER; adds little beyond FEVER while RAGTruth adds realistic AI answers. Candidate for later robustness checks. |
| Building our own labelled set only | Too small for tight confidence intervals; public datasets make results comparable with published work. (A small hand-labelled set is still added for credibility in M5.) |
| Evaluate on full test splits | RAGTruth test has ~2,700 responses; running a paid LLM judge on all their sentences costs more for little extra information. Sampling is stratified and documented; sizes can grow later as a new, versioned manifest. |
| Store raw data in git | Large, and licences (share-alike) make redistribution messier; pinned downloads are reproducible anyway. |

## Consequences
Reproducible splits from ~40 KB of manifests. RAGTruth minority classes are small (114 contradicted test sentences), so their intervals are wide. Sentence-level RAGTruth labels inherit the splitter's choices, frozen in the manifest.

## How I would explain this in an interview
I use FEVER to test the verifier on clean claim–evidence pairs and RAGTruth to test it on real LLM answers. Both are pinned by checksum and the exact examples are frozen in committed manifests, with known leakage removed, so every milestone is measured on identical data.
