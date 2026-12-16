# 0028: Check each cited source on its own with the default verifier; measure on AttributionBench

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M5

## Context
An AI answer can attach "[2]" to a sentence that source 2 does not support, even when another source does. The brief asks GroundCheck to check whether **that** cited source supports the sentence, and to report citation precision (citations whose source supports the claim) and citation recall (supported claims that have a correct citation). We need a method that runs on a CPU, and a public, human-labelled benchmark for the "does this cited text support this claim" step.

## Decision
- **Per-source check.** For every claim, the verifier reads each source alone (cited ones and the others). Five statuses follow: `correct`, `wrong_source`, `unsupported`, `uncited_supported`, `uncited_unsupported`. A citation to an id with no source counts as not supporting. A cited source that contradicts is listed separately. Answer-level precision and recall are `None` when undefined (no citations / nothing supported). Code: `groundcheck/citation_check.py`.
- **Verifier: the M4 default** (`nli-xsmall`, int8, concat, support ≥ 0.05). A dev tuning of the support threshold on AttributionBench, with the rule committed before the run (change only for a gain ≥ 0.01 macro-F1), kept 0.05 (`eval/configs/citation.json`; a test ties it to the factory).
- **Benchmark: AttributionBench** (osunlp, Apache-2.0, pinned at `62569e6` with checksums): dev for tuning, test and test_ood once each. Binary metrics (supports / does not) with group bootstrap intervals.

## Results (run once on test and test_ood; macro-F1, 95% CI)
| Verifier | dev | test | test_ood | Estimated citation precision on test (human 0.500) | Latency / citation |
|---|---|---|---|---|---|
| word overlap (threshold from M1, not tuned here) | 0.620 [0.585, 0.654] | 0.636 [0.608, 0.663] | **0.788** [0.763, 0.811] | 0.648 | 0.1 ms |
| nli-xsmall (default) | 0.665 [0.634, 0.693] | **0.668** [0.640, 0.695] | 0.752 [0.729, 0.774] | 0.377 | 118 ms |
| nli-base | 0.681 [0.648, 0.714] | 0.654 [0.624, 0.682] | 0.760 [0.738, 0.783] | 0.571 | 168 ms |

Runs: `eval/results/2026-12-16_citation_*`.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Verify the claim against all sources together, then compare with the citation | Cannot tell `correct` from `wrong_source`: the verdict may come from another source |
| A separate attribution model (e.g. fine-tuned on AttributionBench train) | Training data and GPU needed; would no longer be the same verifier that checks claims, and needs a new licence review |
| LLM judge per citation | Paid; not approved yet (ADR 0013); can be added through the same `Verifier` interface |
| Switch to nli-base for citations | Better on dev, but worse on test and no clear gain on test_ood, at 1.4× the latency; and M4's rule picked xsmall. Not changed after seeing test |
| Re-tune with a wider threshold grid (below 0.05) | The best value sat at the grid edge; extending the grid after seeing the result would be fitting to dev noise. Recorded as a limitation |

## Consequences
- The citation check costs claims × sources verifier calls; M6 must cap sources per request.
- Measured quality is moderate: about 2 in 3 citations judged the same way as humans on test. The NLI default **under-accepts** citations (estimated citation precision 0.377 vs 0.500), so answer-level citation precision is pessimistic; the UI must say it is an estimate.
- On the out-of-distribution split the plain word-overlap baseline beats both NLI models, so NLI's advantage is not general. Error analysis (M8) should explain why (short references that repeat the claim's words are one likely reason, not yet checked).
- ExpertQA (expert long-form answers) is the hardest subset for every verifier (macro-F1 about 0.53–0.57 on test).

## How I would explain this in an interview
To know whether a citation is right you must read the cited source alone, so I verify each claim against each source separately and derive a status from the pattern. I measured that step on AttributionBench, held out test and an out-of-distribution split, and reported that NLI is only modestly better than word overlap in-distribution and worse out of distribution, and that it under-estimates citation precision. That is why the product shows citation precision as an estimate with its known bias.
