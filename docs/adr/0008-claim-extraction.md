# 0008: Claim extraction with an LLM, plus a rule-based splitter as fallback and baseline

- **Status:** accepted (model choice depends on ADR 0013)
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M2)

## Context
Verification works best on *atomic* claims: one checkable fact each. "Paris, the capital of France, has 2.1 million people" holds two facts that may have different evidence. Each claim must also map back to the exact span of the answer so the UI can highlight it.

## Decision
Two extractors behind one interface:
1. **Rule-based sentence splitter** (regex plus abbreviation handling, no ML). Always available, free, deterministic; also the baseline every other extractor must beat.
2. **LLM extractor with structured output**: the model returns JSON (claims with the index of the source sentence), validated by Pydantic. The span is taken from the source sentence, never trusted from the model's own character offsets.

If the LLM is disabled (demo mode, budget cap) or returns invalid output, the pipeline falls back to the splitter.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Sentence splitting only | Cheap, but compound sentences hide unsupported facts behind supported ones; kept as fallback and baseline. |
| Fine-tuned small seq2seq model | Needs labelled decomposition data and training time we do not have; can be revisited for scale (see SYSTEM_DESIGN, distillation). |
| spaCy / NLTK sentence segmentation | Extra large dependency for a task where simple rules are close enough; can be swapped in behind the same interface if M2 evaluation shows the rules are weak. |

## Consequences
Extraction quality is measured on a small hand-labelled set in M2. LLM extraction adds cost and latency per answer (one call per answer, not per claim).

## Update (M2)
Implemented as `groundcheck/claims/`. Citation markers such as `[1]` are parsed and kept on each claim but removed from the text the LLM sees. The default is the rule-based extractor: the LLM extractor is used only when an API key is set and demo mode is off (`groundcheck/claims/factory.py`). Measured on the gold set (ADR 0023), the rule-based extractor bundles about two gold claims per sentence and misses claims whose subject is a pronoun; LLM extractor scores are not measured yet, because no paid API call has been approved.

## How I would explain this in an interview
An LLM is good at turning a compound sentence into separate facts, but I never trust it for offsets, so every claim points back to a real sentence span. A plain splitter is both the free fallback and the baseline the LLM has to beat in evaluation.
