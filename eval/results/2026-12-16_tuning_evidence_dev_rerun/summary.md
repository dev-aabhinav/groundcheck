# How the default verifier reads evidence (M8, dev only)

Model nli-deberta-v3-xsmall-int8, bm25-rerank, top 5. Commit `296ca0a`, dirty False. The rule is in eval/tune_evidence.py's docstring.

| Candidate | Thresholds (support, contradict) | FEVER dev F1 | RAGTruth dev F1 | Mean | RAGTruth flag P / R / F1 | RAGTruth F1 vs baseline [95% CI] | Model ms mean / p95 | Passes |
|---|---|---|---|---|---|---|---|---|
| baseline | 0.05, 0.95 | 0.744 | 0.317 | 0.531 | 0.185 / 0.787 / 0.299 | – | 30 / 56 | – |
| skip | 0.05, 0.5 | 0.727 | 0.328 | 0.528 | 0.189 / 0.779 / 0.304 | +0.011 [-0.017, +0.039] | 30 / 61 | no |
| hybrid | 0.05, 0.95 | 0.744 | 0.353 | 0.549 | 0.206 / 0.730 / 0.322 | +0.036 [+0.025, +0.047] | 98 / 196 | no |
| hybrid+skip | 0.05, 0.5 | 0.728 | 0.364 | 0.546 | 0.212 / 0.730 / 0.329 | +0.047 [+0.017, +0.076] | 91 / 186 | no |

Gates per candidate (rule 3):

- skip: failed a_ragtruth_interval_above_0, b_fever_within_tolerance
- hybrid: failed d_latency_within_limit
- hybrid+skip: failed b_fever_within_tolerance, d_latency_within_limit

**Winner:** none (default unchanged)
