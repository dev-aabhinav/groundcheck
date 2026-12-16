# How the default verifier reads evidence (M8, dev only)

Model nli-deberta-v3-xsmall-int8, bm25-rerank, top 5. Commit `9c04e2a`, dirty False. The rule is in eval/tune_evidence.py's docstring.

| Candidate | Thresholds (support, contradict) | FEVER dev F1 | RAGTruth dev F1 | Mean | RAGTruth flag P / R / F1 | RAGTruth F1 vs baseline [95% CI] | Model ms mean / p95 | Passes |
|---|---|---|---|---|---|---|---|---|
| baseline | 0.05, 0.95 | 0.744 | 0.317 | 0.531 | 0.185 / 0.787 / 0.299 | – | 30 / 56 | – |
| skip | 0.05, 0.5 | 0.727 | 0.328 | 0.528 | 0.189 / 0.779 / 0.304 | +0.011 [-0.017, +0.039] | 30 / 61 | no |
| hybrid | 0.05, 0.9 | 0.741 | 0.355 | 0.548 | 0.207 / 0.730 / 0.322 | +0.037 [+0.021, +0.058] | 111 / 295 | no |
| hybrid+skip | 0.05, 0.5 | 0.727 | 0.355 | 0.541 | 0.204 / 0.689 / 0.315 | +0.038 [+0.009, +0.067] | 117 / 307 | no |

Gates per candidate (rule 3):

- skip: failed a_ragtruth_interval_above_0, b_fever_within_tolerance
- hybrid: failed d_latency_within_limit
- hybrid+skip: failed b_fever_within_tolerance, d_latency_within_limit

**Winner:** none (default unchanged)
