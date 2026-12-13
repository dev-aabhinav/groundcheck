"""The LLM client interface shared by the claim extractor and (M4) the LLM judge."""

from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field


class LLMError(Exception):
    """Any failure to get a usable answer: network/API error, refusal, cut-off
    output or invalid JSON. Callers catch this one type and fall back.

    `cost_usd` is what the failed call still cost (tokens are billed even when
    the answer is unusable), so budgets stay accurate.
    """

    def __init__(self, message: str, cost_usd: float = 0.0) -> None:
        super().__init__(message)
        self.cost_usd = cost_usd


class LLMResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    data: dict[str, Any]  # the parsed JSON object the model returned
    model: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cost_usd: float = Field(ge=0.0)


class LLMClient(Protocol):
    model: str

    def complete_json(
        self, *, system: str, user: str, schema: dict[str, Any], max_tokens: int
    ) -> LLMResponse:
        """Ask for one JSON object matching `schema`. Raises LLMError on failure."""
        ...
