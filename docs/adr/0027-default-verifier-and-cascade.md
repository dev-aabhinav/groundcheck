# 0027: Default verifier is DeBERTa-v3 xsmall NLI (int8, passages read together); the LLM cascade stays off until measured

- **Status:** accepted
- **Date:** 2026-12-15
- **Milestone:** M4

## Context
ADR 0012 planned an open DeBERTa-v3 NLI model, exported to ONNX and quantized, as the first verifier, with the checkpoint chosen in M4. ADR 0013 proposed an LLM judge for the claims NLI is unsure about, but it needs paid calls and the owner has not yet approved them. Verification is scored on FEVER (clean claims with given evidence) and RAGTruth (real AI answers against the context they were written from), with macro-F1 as the headline (ADR 0022).

Each verifier reads at most 5 sentences per claim, chosen by the default retrieval (ADR 0026), because NLI models read at most 512 tokens and RAGTruth contexts are much longer.

## Decision
- **Model:** `cross-encoder/nli-deberta-v3-xsmall`, the maintainers' int8 ONNX export (`onnx/model_quint8_avx2.onnx`), pinned to commit `a150876`. Apache-2.0. Trained on SNLI and MultiNLI only, so neither benchmark leaked into training.
- **Reading mode:** *concat*: the 5 passages are joined in document order into one premise, one model call per claim.
- **Decision rule:** supported if P(entailment) ≥ **0.05**; contradicted if P(contradiction) ≥ **0.95**; the larger wins if both pass; otherwise not enough info.
- **Cascade:** built (`CascadeVerifier`, NLI first, LLM judge when NLI confidence < **0.85**, NLI verdict kept if the judge fails or the budget is spent) but **used only when an API key is set and demo mode is off**. Default product behaviour is NLI alone.
- All values live in `groundcheck/verifiers/factory.py`; a test checks them against `eval/configs/nli.json`.

## How the choice was made (dev only, rule committed before any run)
`eval/tune_nli.py` scored 12 configurations (3 sizes × fp32/int8 × concat/max) on FEVER dev (1,000 claims) and RAGTruth dev (991 sentences), tuned both thresholds on a 0.05–0.95 grid for the best mean macro-F1, then applied:
1. int8 unless it loses more than 0.01 mean macro-F1 against fp32;
2. the best configuration, unless a faster one is within 0.01 of it;
3. escalation threshold: the largest value that sends at most 25% of dev claims to the judge.

| Configuration (int8, concat) | FEVER dev | RAGTruth dev | Mean | Model time per claim | int8 loss vs fp32 |
|---|---|---|---|---|---|
| xsmall | 0.744 | 0.317 | 0.531 | 29 ms | 0.005 |
| small | 0.696 | 0.337 | 0.516 | 35 ms | 0.002 |
| base | 0.724 | 0.353 | 0.539 | 68 ms | 0.007 |

- **Quantization:** int8 lost at most 0.009 mean macro-F1 in all six size × mode pairs, so int8 is used everywhere. Its files are about a third of fp32's size (87 vs 284 MB for xsmall).
- **Mode:** concat beat max for every model (by 0.03–0.05 mean macro-F1): RAGTruth answer sentences often combine facts from several sentences.
- **Size:** base was best on mean (0.539), xsmall within 0.01 (0.531) and over twice as fast, so rule 2 picks xsmall.
- Full grid: [eval/results/2026-12-15_tuning_nli_dev](../../eval/results/2026-12-15_tuning_nli_dev/summary.md).

## Test confirmation (each variant run once after the choice)
| Verifier | FEVER test macro-F1 | RAGTruth test macro-F1 | RAGTruth flag recall | Latency per claim (FEVER / RAGTruth, incl. retrieval) |
|---|---|---|---|---|
| word overlap (baseline) | 0.332 [0.316, 0.350] | 0.333 [0.318, 0.348] | 0.514 | 0.01 / 0.08 ms |
| **nli-xsmall (default)** | **0.746 [0.725, 0.764]** | **0.321 [0.299, 0.347]** | 0.798 | 23 / 184 ms |
| nli-small | 0.684 [0.664, 0.706] | 0.313 [0.296, 0.333] | 0.755 | 24 / 192 ms |
| nli-base | 0.697 [0.676, 0.717] | 0.335 [0.317, 0.352] | 0.603 | 49 / 237 ms |

## What this does and does not show
- **FEVER: a large, clear gain.** 0.746 vs 0.332 for word overlap, and contradictions are now detected (contradicted F1 0.744; word overlap 0.000).
- **RAGTruth: no gain over the baseline.** 0.321 vs 0.333, intervals overlapping. The NLI model rarely gives high entailment to correct answer sentences (median P(entailment) for supported RAGTruth dev sentences: 0.059), so the tuned support threshold sits at the bottom of the grid and 45% of supported test sentences (1,221 of 2,719) are still flagged. It catches more problems than word overlap (flag recall 0.798 vs 0.514) but at a cost of many false alarms (flag precision 0.144). This is the main open problem for M8 error analysis.
- **The thresholds sit at the edges of the grid** (0.05 and 0.95). The grid was fixed in advance; the edge values say the model's probabilities are badly calibrated on these data (ECE 0.53 on RAGTruth test), not that a finer grid would fix it.
- **Escalating by NLI confidence does not yet target NLI's errors.** On dev, NLI accuracy on the claims it would escalate (0.714) is *higher* than on the claims it keeps (0.607). With a 0.05 support threshold, many correct "supported" verdicts have low confidence. So the cascade as configured would spend money on claims NLI already gets right; a better escalation signal (e.g. the entailment–contradiction margin, or task type) is needed before it is enabled. Whether the LLM judge is accurate is **not measured yet**.

## Alternatives considered
| Option | Why not (now) |
|---|---|
| `nli-base` as default | Best on dev mean and on RAGTruth test, but over twice as slow and within the 0.01 tolerance on dev. Available as `nli-base`. |
| fp32 models | No measurable gain over int8 (≤ 0.009), three times the size. |
| Max mode (score each passage, keep the strongest) | Worse on every model; it cannot combine facts from two sentences. Kept in code because it gives an exact per-passage quote. |
| `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli` | Trained on FEVER, so FEVER scores would not be a fair test; no official ONNX export. |
| Models trained on many NLI-like tasks (e.g. tasksource) | Their training sets include FEVER-derived data; leakage could not be ruled out cheaply. |
| Enabling the cascade by default | Costs money, needs approval (ADR 0013), and its trigger is not yet shown to help (above). |
| Argmax instead of thresholds | Ignores that the model's probabilities are miscalibrated on our data; thresholds tuned on dev do better and are explicit. |

## Consequences
- The product works offline and free with NLI alone; FEVER-style claims are checked well, real AI answers much less so. The UI must say this plainly, and the RAGTruth numbers are the ones that describe real use.
- Model download for the default verifier: about 87 MB (plus 91 MB for the re-ranker).
- M5 can build on `quote` and `evidence_index`; in concat mode the quote is the most relevant passage, not proof by itself.
- M8 must analyse RAGTruth false alarms by task (data-to-text JSON contexts are the worst on dev) and test a better escalation signal before the cascade is switched on.

## How I would explain this in an interview
I compared three model sizes, two precisions and two ways of reading evidence, with a selection rule I committed before running anything. Quantization cost nothing measurable, reading passages together beat reading them one by one, and the smallest model was within a point of the largest at less than half the latency, so it won by the rule. On test it more than doubles macro-F1 on FEVER, but on real AI answers it does not beat word overlap, and its confidence does not tell its errors apart, so I did not switch on the paid cascade. I would rather show that than a single flattering number.
