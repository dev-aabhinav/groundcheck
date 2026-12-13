# 0007: Three verdict labels: Supported, Contradicted, Not enough info

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
Each claim gets a verdict against its evidence. The label set must match what users need ("is this backed up?") and what public datasets and NLI models provide.

## Decision
Exactly three labels: `supported`, `contradicted`, `not_enough_info` (`groundcheck.schemas.Label`), each with a confidence in [0, 1] and an evidence quote.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Binary supported / unsupported | Merges "the source says the opposite" with "the source does not mention it". Those need different fixes (remove the claim vs. find a source), and a contradiction is a much stronger warning. |
| A 1–5 support score | Not directly comparable with labelled datasets; harder to evaluate with precision/recall. |
| More labels (partially supported, outdated, ...) | Rarely labelled consistently by humans; would make the evaluation noisy. Partial support can later be handled by splitting claims more finely. |

## Consequences
Maps directly to FEVER (SUPPORTS / REFUTES / NOT ENOUGH INFO) and to NLI outputs (entailment / contradiction / neutral). Datasets with only binary labels (e.g. hallucinated vs. not) need a documented mapping in M1.

## How I would explain this in an interview
I used the same three labels as FEVER and NLI models, because "contradicted" and "not mentioned" are different failures with different fixes. It also means my labels line up with public datasets without awkward conversions.
