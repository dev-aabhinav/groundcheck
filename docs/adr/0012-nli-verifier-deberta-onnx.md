# 0012: Open DeBERTa-v3 NLI model, exported to ONNX and quantized, as the first verifier

- **Status:** accepted (exact checkpoint chosen in M4)
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M4)

## Context
Natural language inference (NLI) decides whether a premise (the evidence passage) entails, contradicts or is neutral to a hypothesis (the claim). That maps directly onto our three labels (ADR 0007). It must be fast and free per call so most claims never need a paid LLM.

## Decision
A DeBERTa-v3 NLI model fine-tuned on MNLI/FEVER/ANLI-style data (candidates: `MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli`, `cross-encoder/nli-deberta-v3-base`; current options and licences are re-checked in M4 when we can download them). Exported to ONNX and dynamically quantized to int8 for CPU inference with onnxruntime. We measure accuracy loss from quantization against the unquantized model before accepting it.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Larger NLI models (DeBERTa-v3-large) | More accurate but several times slower on CPU; kept as a comparison point in M4 if time allows. |
| AlignScore-style factual-consistency models | Strong on long evidence, but heavier and with a more complex setup; a candidate for a later comparison. |
| PyTorch inference without ONNX | Simpler export path, but larger runtime dependency and slower CPU inference. |
| Only an LLM judge | Paid per claim, slower, non-deterministic. |

## Consequences
Requires an export step and a test that the ONNX model matches PyTorch outputs. NLI models have short input limits (~512 tokens), which is why retrieval returns passages, not whole pages.

## How I would explain this in an interview
NLI is exactly the question "does this text back up that statement, contradict it, or neither", so a model trained for it is a natural fact-checker. Exporting to ONNX and quantizing makes it cheap enough on CPU to run on every claim, and I measured how much accuracy quantization costs before using it.
