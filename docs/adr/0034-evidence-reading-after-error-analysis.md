# 0034: After error analysis, keep the default verifier; add an opt-in "hybrid" reading mode

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M8

## Context
The default verifier `nli-xsmall` (ADR 0027) does well on FEVER (test macro-F1 0.746) but no better than word overlap on RAGTruth (0.321 against 0.333). M8 asked for an error analysis on dev, at least one targeted change, one re-run of the test split, and an honest before/after.

The error analysis (`eval/error_analysis.py`, run `eval/results/2026-12-16_error_analysis_ragtruth_dev`) looked at the largest error: claims labelled supported but predicted "not enough info" or "contradicted". There are 424 of them out of 869 supported RAGTruth dev claims. Rules sorted every miss into one pile:
- **44: one passage is enough on its own.** A single selected passage gets P(entailment) ≥ 0.5, but the five passages joined into one premise do not pass the threshold. Example: the claim "Joseph, Missouri, was found guilty in 2012 of failure to report suspected child abuse" appears word for word as one passage (P = 0.99 alone, 0.07 joined).
- **93: punctuation passages.** At least half of the five selected passages are JSON punctuation such as `{` or `},`. This happened only in Data2txt answers.
- **287: other.** A random sample of 30 was labelled by hand (the developer's judgement):

  | Pattern | Count |
  |---|---|
  | needs two or more passages | 10 |
  | meta-statements ("Unable to answer…") | 5 |
  | facts held in JSON fields | 4 |
  | summaries or judgements | 4 |
  | paraphrases | 3 |
  | questionable labels | 2 |
  | bullet-point fragments | 1 |
  | retrieval missed the evidence | 1 |

Truncation was ruled out: no premise plus claim exceeds the model's 512 tokens.

## Decision
Two targeted changes were built and tested:
- **`skip_wordless`:** the evidence selector drops passages with fewer than two real words before ranking.
- **`hybrid` NLI mode:**
  - entailment is the larger of the joined-premise score and the best single-passage score;
  - contradiction comes from the joined premise only, because single passages gave many spurious contradictions, which is why "max" mode lost in M4.

A selection rule was committed before any candidate was scored (`eval/tune_evidence.py`, commit `9c04e2a`):
- **Candidates:** four (baseline, skip, hybrid, hybrid+skip).
- **Thresholds:** each candidate is tuned with the M4 grid and objective.
- **Gates:** a candidate passes only if all of these hold against the baseline:
  - the paired bootstrap interval of its RAGTruth dev macro-F1 gain is above 0;
  - its FEVER dev macro-F1 is at most 0.01 lower;
  - its RAGTruth dev flag F1 is not lower;
  - its mean model time per claim is at most 3× the baseline's.

Results on dev (`eval/results/2026-12-16_tuning_evidence_dev_rerun`):
- **skip** did not help. The gain was +0.011 with an interval that includes 0, and FEVER fell 0.017.
- **hybrid** passed every quality gate (+0.036 [+0.025, +0.047] RAGTruth macro-F1; FEVER unchanged) but failed the latency gate.
  - First run: 111 ms against a limit of 90 ms.
  - A second run batched the single passages separately from the long joined premise. That changes no prediction meaningfully, but it was still 98 ms.
  - Both runs are committed (`…_tuning_evidence_dev` and `…_rerun`).

So, as the rule says:
- **The default does not change.** It stays `nli-xsmall`, reading the passages joined.
- **Hybrid ships as an opt-in variant, `nli-xsmall-hybrid`,** with its dev-chosen thresholds (0.05, 0.95). The gate was not loosened after seeing the numbers.
- **`skip_wordless` stays available but off.**

Because hybrid is the change that M8 produced, it was run once on the test split, and the before/after is reported (`eval/results/2026-12-16_comparison_test_hybrid_vs_default`, paired group bootstrap):

| Test split, hybrid − default | Value [95% CI] |
|---|---|
| RAGTruth macro-F1 | +0.026 [+0.021, +0.031] (0.321 → 0.347) |
| RAGTruth flag precision | +0.018 [+0.012, +0.024] (0.144 → 0.162) |
| RAGTruth flag recall | −0.035 [−0.060, −0.012] (0.798 → 0.763) |
| RAGTruth flag F1 | +0.023 [+0.015, +0.032] |
| RAGTruth ECE | 0.527 → 0.452 |
| FEVER macro-F1 | 0.746 → 0.746 (tied) |
| Mean latency per claim | FEVER 23 → 51 ms; RAGTruth 184 → 285 ms |

## Consequences
- **What test confirms.** The dev finding holds on test: a real but small RAGTruth gain. Hybrid now edges past word overlap's 0.333 on RAGTruth, but the intervals overlap, so it is not a clear win over the baseline. Flag precision on RAGTruth is still low (about one flag in six is right).
- **The trade-off.** Hybrid trades about 4 points of flag recall for fewer false alarms. Whether that, at 1.5–2× the time per claim, should become the product default is a product decision. It is not reopened here, because the gate was set in advance.
- **Not addressed.** The larger error piles are untouched: claims that need several passages, meta-statements, and JSON sources. Promising next steps:
  - turning JSON into readable sentences before retrieval;
  - dropping meta-statements in claim extraction.
- **Citation check unchanged.** The citation check and the product use the default verifier, so their numbers (M5, M6) stay valid.
