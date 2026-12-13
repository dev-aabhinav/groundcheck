"""List prices used to compute the cost of every LLM call from its token counts.

Prices are copied from Anthropic's published price list as of PRICES_AS_OF and
must be re-checked before enabling paid calls (see ADR 0013). Cost in eval
results is computed from the real token counts each response reports.
"""

PRICES_AS_OF = "2026-11-03"

# model id -> (USD per 1M input tokens, USD per 1M output tokens)
PRICES_PER_MILLION_TOKENS: dict[str, tuple[float, float]] = {
    # Haiku 5.5's price applies to prompts up to 100K tokens; our prompts are far smaller.
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Dollar cost of one call. Unknown models raise instead of costing $0,
    so a new model can never make spending invisible."""
    if model not in PRICES_PER_MILLION_TOKENS:
        raise KeyError(f"no price for model {model!r}; add it to pricing.py first")
    input_price, output_price = PRICES_PER_MILLION_TOKENS[model]
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000
