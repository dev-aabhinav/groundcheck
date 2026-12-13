# 0022: Macro-F1 and flag precision/recall as headline metrics, with group bootstrap intervals

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M1

## Context
Labels are imbalanced (RAGTruth test is 91% supported), test sets are samples, and sentences of one answer are correlated. Metrics must not reward trivial strategies, and every number needs an uncertainty estimate.

## Decision
- **Headline:** macro-F1 over the three labels, plus precision and recall of *flagging* (contradicted or not enough info vs supported).
- **Also reported:** per-label precision/recall/F1, confusion matrix, accuracy, ECE with 10 bins (plus reliability-bin data for charts), latency per claim (mean/p50/p95), cost per 1,000 claims.
- **Uncertainty:** 95% percentile bootstrap, 1,000 resamples, fixed seed, resampling whole groups (a FEVER claim; a RAGTruth response). All metrics are computed on the same resamples.
- Metrics are hand-written on NumPy arrays and cross-checked against scikit-learn in tests.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Accuracy as headline | The majority baseline reaches 0.914 accuracy on RAGTruth test while catching nothing (measured in M1). |
| Micro-F1 / weighted F1 | Dominated by the majority label for the same reason. |
| Example-level bootstrap | Treats sentences of one answer as independent, giving intervals that are too narrow. |
| Analytic (normal-approximation) intervals | Do not exist in a simple form for macro-F1 or ECE; the bootstrap works for every metric the same way. |
| Brier score / log loss for calibration | Need a full probability for every label; our verdicts carry one confidence. ECE works with that and is easy to explain; revisit if verifiers expose full distributions. |

## Consequences
Runs take a few seconds longer (1,000 resamples). Headline numbers cannot be gamed by predicting the majority label. ECE must always be read next to macro-F1, since a trivial verifier can be well calibrated.

## How I would explain this in an interview
I report macro-F1 and flag precision/recall because accuracy rewards always saying "supported" on imbalanced data; I showed that with a majority baseline. Every number has a 95% bootstrap interval that resamples whole answers, because sentences from the same answer are not independent.
