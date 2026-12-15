# NLI tuning on dev

- Date: 2026-12-15 · commit `8a0a4af` (dirty: False)
- Command: `uv run python eval/tune_nli.py`
- Objective: mean macro-F1 across FEVER dev and RAGTruth dev; thresholds 0.05 to 0.95
- Evidence: top 5 passages per claim from `bm25-rerank`
- Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz

| Model | Mode | Support t | Contradict t | FEVER dev macro-F1 | RAGTruth dev macro-F1 | Mean | int8 loss vs fp32 | Model ms/claim (mean, p95) |
|---|---|---|---|---|---|---|---|---|
| nli-deberta-v3-xsmall | concat | 0.05 | 0.95 | 0.752 | 0.318 | 0.535 | – | 28 / 59 |
| nli-deberta-v3-xsmall | max | 0.05 | 0.95 | 0.741 | 0.238 | 0.489 | – | 46 / 105 |
| nli-deberta-v3-xsmall-int8 | concat | 0.05 | 0.95 | 0.744 | 0.317 | 0.531 | +0.005 | 29 / 59 |
| nli-deberta-v3-xsmall-int8 | max | 0.05 | 0.9 | 0.726 | 0.238 | 0.482 | +0.008 | 53 / 112 |
| nli-deberta-v3-small | concat | 0.05 | 0.6 | 0.725 | 0.312 | 0.518 | – | 34 / 71 |
| nli-deberta-v3-small | max | 0.05 | 0.9 | 0.726 | 0.246 | 0.486 | – | 64 / 151 |
| nli-deberta-v3-small-int8 | concat | 0.05 | 0.95 | 0.696 | 0.337 | 0.516 | +0.002 | 35 / 70 |
| nli-deberta-v3-small-int8 | max | 0.05 | 0.9 | 0.683 | 0.272 | 0.478 | +0.009 | 67 / 155 |
| nli-deberta-v3-base | concat | 0.05 | 0.25 | 0.746 | 0.345 | 0.546 | – | 70 / 138 |
| nli-deberta-v3-base | max | 0.05 | 0.95 | 0.749 | 0.252 | 0.500 | – | 120 / 288 |
| nli-deberta-v3-base-int8 | concat | 0.1 | 0.85 | 0.724 | 0.353 | 0.539 | +0.007 | 68 / 133 |
| nli-deberta-v3-base-int8 | max | 0.05 | 0.95 | 0.720 | 0.284 | 0.502 | -0.002 | 129 / 292 |

**Default:** `nli-xsmall` = {'model': 'nli-deberta-v3-xsmall-int8', 'mode': 'concat', 'support_threshold': 0.05, 'contradict_threshold': 0.95}

Per-size variants: `nli-xsmall` = nli-deberta-v3-xsmall-int8 (concat), `nli-small` = nli-deberta-v3-small-int8 (concat), `nli-base` = nli-deberta-v3-base-int8 (concat)

## Cascade escalation (default configuration, both dev splits)

| Escalate below | Share escalated | NLI accuracy on kept | NLI accuracy on escalated |
|---|---|---|---|
| 0.5 | 0.161 | 0.619 | 0.697 |
| 0.55 | 0.170 | 0.619 | 0.696 |
| 0.6 | 0.179 | 0.619 | 0.692 |
| 0.65 | 0.185 | 0.617 | 0.699 |
| 0.7 | 0.195 | 0.616 | 0.697 |
| 0.75 | 0.205 | 0.614 | 0.702 |
| 0.8 | 0.218 | 0.610 | 0.710 |
| 0.85 | 0.234 | 0.607 | 0.714 |
| 0.9 | 0.265 | 0.605 | 0.706 |
| 0.95 | 0.321 | 0.589 | 0.722 |

Chosen escalation threshold: 0.85. These are dev numbers after tuning on dev, so they are optimistic; test numbers come from `run_eval.py`.
