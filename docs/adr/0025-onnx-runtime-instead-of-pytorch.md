# 0025: Run embedding and cross-encoder models with ONNX Runtime, not PyTorch

- **Status:** accepted (changes the library named in ADRs 0010 and 0011)
- **Date:** 2026-12-13
- **Milestone:** M3

## Context
ADRs 0010 and 0011 planned to use the `sentence-transformers` library. It needs PyTorch, and a default PyTorch install on Linux also pulls the CUDA libraries, several GB that are useless on a CPU-only laptop and bloat the Docker image. The candidate models (`BAAI/bge-small-en-v1.5`, `sentence-transformers/all-MiniLM-L6-v2`, `cross-encoder/ms-marco-MiniLM-L6-v2`) all publish official ONNX exports in their Hugging Face repos.

## Decision
- Run the published `onnx/model.onnx` files with `onnxruntime` (CPU provider) and tokenize with the `tokenizers` library.
- Download with `huggingface_hub`, **pinned to a commit hash** per model, into `GROUNDCHECK_MODEL_DIR` (git-ignored).
- Re-implement the two small steps the library did for us, copied from each model's configuration:
  - pooling: CLS for bge, mean over real tokens for MiniLM;
  - L2 normalisation.

## Alternatives considered
| Option | Why rejected |
|---|---|
| `sentence-transformers` + CPU-only PyTorch wheels | The CPU wheel index is a separate host that is not reachable from this build environment, and the install is still several hundred MB; two runtimes would be needed once NLI uses ONNX (ADR 0012). |
| `fastembed` | Convenient wrapper over ONNX, but it pins its own model list and download sources; we want explicit, pinned model files. |
| Exporting models ourselves | Needs PyTorch at export time; official exports already exist. |

## Consequences
- Small install, fast CPU inference, and one runtime for retrieval and NLI.
- We own the pooling and normalisation code, so a mistake would silently degrade vectors. This is guarded by:
  - pooling modes copied from each model's `1_Pooling/config.json`;
  - an opt-in test with the real models (`GROUNDCHECK_TEST_MODELS=1`);
  - a sanity check against the cross-encoder's documented output: −4.320 for the published "museums" example, reproduced to three decimals.
- CI never downloads models: unit tests use small fakes behind `TextEncoder` and `PairScorer` protocols.

## How I would explain this in an interview
PyTorch would have been a multi-gigabyte dependency only to run two 22M-parameter models on CPU. The model authors publish ONNX exports, so I run them with ONNX Runtime and the tokenizers library. The price is that I implement pooling myself, so I copied the pooling settings from each model's own configuration and checked outputs against the published reference values.
