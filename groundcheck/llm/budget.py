"""A spending cap around any LLM client.

Desk analogy: the petty-cash box. Once it is empty, nobody may phone the
expensive outside expert; the desk falls back to its own staff.
"""

from typing import Any

from groundcheck.llm.base import LLMClient, LLMError, LLMResponse


class BudgetExceeded(LLMError):
    """Raised instead of calling the API once the cap is reached. It is an
    LLMError, so callers that already fall back on LLM failures (extractor,
    judge, cascade) need no extra code."""


class BudgetedClient:
    """Wraps a client; refuses new calls once `spent` reaches `max_cost_usd`.

    The check happens before each call, so the cap can be overshot by at most
    one call's cost. A hard pre-call estimate would need token counting.
    """

    def __init__(self, client: LLMClient, max_cost_usd: float) -> None:
        if max_cost_usd < 0:
            raise ValueError("max_cost_usd must be >= 0")
        self.client = client
        self.model = client.model
        self.max_cost_usd = max_cost_usd
        self.spent = 0.0
        self.exhausted = False  # True once a call was refused

    def complete_json(
        self, *, system: str, user: str, schema: dict[str, Any], max_tokens: int
    ) -> LLMResponse:
        if self.spent >= self.max_cost_usd:
            self.exhausted = True
            raise BudgetExceeded(f"budget of ${self.max_cost_usd:.4f} used up")
        try:
            response = self.client.complete_json(
                system=system, user=user, schema=schema, max_tokens=max_tokens
            )
        except LLMError as error:
            self.spent += error.cost_usd  # failed calls are billed too
            raise
        self.spent += response.cost_usd
        return response
