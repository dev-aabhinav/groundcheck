# 0023: Evaluate claim extraction on a small hand-labelled set with word-overlap matching

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M2

## Context
ADR 0008 adds two claim extractors (rule-based sentences and an LLM that writes atomic claims). We need numbers that show whether the LLM is worth its cost. No public dataset labels atomic claims for the kind of answers we check (RAG answers over passages, reviews and news), and labelling is slow, so the set will be small. Predicted claims are rewritten text, so exact string match is useless; we need a matching rule that is cheap, deterministic and explainable.

## Decision
- **Gold set:** 18 RAGTruth answers (6 per task: QA, summary, data-to-text; 2 dev and 4 test each), drawn with seed 13 from the upstream train split, excluding every answer already used in `ragtruth_dev`. Gold claims are written per sentence following `eval/extraction/GUIDELINES.md`, which match the LLM extractor's prompt. Dev: 103 gold claims; test: 190.
- **Matching:** a predicted claim covers a gold claim if (1) they come from the same sentence, (2) at least 75% of the gold claim's content words (stop words removed, one common suffix stripped) appear in the prediction, and (3) at least 50% of the gold claim's *distinctive* words (not used by any other gold claim of that sentence) appear too.
- **Metrics:** claim recall (gold claims covered), claim precision (predictions that cover at least one gold claim), atomicity (gold claims covered per matched prediction; 1 is ideal), and check-worthy sentence precision/recall. 95% intervals from a bootstrap over answers (1,000 resamples).
- **Ceiling:** feeding the gold claims back in as predictions gives recall 1.0, precision 1.0 and atomicity 1.014 (a few gold claims share most words with a sibling). This is checked in a test.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Embedding similarity or an LLM as the matcher | More forgiving of paraphrase, but adds a model (and possibly cost) to the measuring stick, and is harder to explain. The LLM extractor is told to keep the answer's wording, so word overlap is fair to it. |
| Only rule 2 at 60% (first draft) | A unit test showed it lets "opened in 1990" cover "opened in Paris" (the shared subject words carry it), and "It serves vegan pizza" cover "The Blue Cafe serves vegan pizza". Atomicity and self-containedness could not be measured. |
| FActScore-style atomic fact datasets | Built for biographies; our answers are RAG outputs over passages, reviews and structured data. |
| Larger set with several annotators | Best practice, but needs people; noted as future work. |

## Consequences
- Scores are indicative only: 6 dev and 12 test answers, a single annotator, no agreement figure. Intervals are wide and are always reported.
- **Honest history of the rule:** the first draft (rule 2 at 60%) was run once on dev before the unit test exposed its weakness. The rule was then fixed as above, using the toy test and the dev split only. The test split was scored once, after the fix.
- The gold set shares its definition of a claim with the LLM prompt, so it measures how well an extractor follows our definition, not a universal one.

## How I would explain this in an interview
I could not find a labelled set of atomic claims for RAG answers, so I labelled 18 answers myself, with written guidelines and a dev/test split. To match rewritten claims to gold claims I use word overlap with one extra rule: the words that make a claim different from its neighbours must be there. Without that rule, a claim about the founding year would "match" the claim about the founding city. The rule is cheap and explainable. The set is small, so I report intervals and treat the numbers as indicative.
