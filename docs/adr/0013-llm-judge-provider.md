# 0013: Hosted LLM for the judge and claim extractor

- **Status:** proposed (needs the owner's approval before any paid call)
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M2 and M4)

## Context
The LLM judge handles hard cases the NLI model is unsure about (ADR 0012, cascade in M4), and the LLM extractor splits answers into atomic claims (ADR 0008). Both need strict structured JSON output, low cost per call and low latency. Every paid call is bounded by the budget cap, rate limit and demo mode (M6).

## Decision (proposed)
Use the Anthropic Claude API through the official `anthropic` Python SDK, with structured outputs (`output_config.format` with a JSON schema) so responses are validated JSON. Proposed default model: **Claude Haiku 5.5** (`claude-haiku-5-5`), the cheapest current Claude model, with the model id kept in settings so a stronger model can be compared in M4.

Published list prices as of the Anthropic price list dated 2026-11-03 (re-checked before enabling paid calls):

| Model | Input $/1M tokens | Output $/1M tokens |
|---|---|---|
| Claude Haiku 5.5 | 0.10 | 0.50 |
| Claude Sonnet 5.5 | 2.00 | 10.00 |
| Claude Opus 5.5 | 4.00 | 20.00 |

Cost per 1,000 claims will be **measured** in M4 from real token counts (`usage` field of each response), not estimated.

The provider sits behind a small `LLMClient` interface so unit tests use a fake client and never call the network.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Other hosted LLM providers | Viable; not chosen to keep one SDK and one key. Their current prices were not checked for this ADR; the interface keeps switching cheap. |
| Local open model (e.g. via llama.cpp) | Free per call, but slow on CPU for a judge that must reason over evidence, and quality at laptop size is noticeably lower. Remains a fallback if the owner declines paid APIs. |
| A larger model as default | Several times the price; only justified if M4 measurements show the cheap model is not accurate enough. |

## Consequences
Requires an API key (environment variable only, never committed) and approval for spending. Demo mode and the cascade keep paid calls to the uncertain minority of claims.

## How I would explain this in an interview
I put the LLM behind an interface, defaulted to the cheapest capable model, and used schema-constrained JSON so the output is machine-checkable. The cascade only calls it when the free NLI model is unsure, and the cost per thousand claims in my results is measured from real token usage.
