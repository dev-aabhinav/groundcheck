"""LLMClient implementation for the Anthropic Claude API (official `anthropic` SDK).

Uses structured outputs: `output_config.format` with a JSON schema makes the
API return text that is valid JSON for that schema, so we parse instead of
scraping free text. We still validate the result ourselves downstream.
"""

import json
from typing import Any, Literal

import anthropic
from anthropic.types import MessageParam, OutputConfigParam

from groundcheck.llm.base import LLMError, LLMResponse
from groundcheck.llm.pricing import cost_usd

DEFAULT_MODEL = "claude-haiku-5-5"
Effort = Literal["low", "medium", "high", "xhigh", "max"]


class AnthropicClient:
    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_MODEL,
        effort: Effort = "low",
        timeout_seconds: float = 30.0,
    ) -> None:
        cost_usd(model, 0, 0)  # fail at start-up, not mid-request, if the model has no price
        self.model = model
        # Effort controls how much the model thinks before answering (and so
        # output tokens and cost). Extraction and labelling are routine, so "low".
        self.effort = effort
        # The SDK retries rate limits and server errors itself (2 retries by default).
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout_seconds)

    def complete_json(
        self, *, system: str, user: str, schema: dict[str, Any], max_tokens: int
    ) -> LLMResponse:
        # Typed with the SDK's own TypedDicts so mypy checks the request shape.
        messages: list[MessageParam] = [{"role": "user", "content": user}]
        output_config: OutputConfigParam = {
            "effort": self.effort,
            "format": {"type": "json_schema", "schema": schema},
        }
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                output_config=output_config,
            )
        except anthropic.APIError as error:  # base class of every SDK error
            raise LLMError(f"Anthropic API error: {error}") from error

        # Bill first: tokens were spent even if the answer turns out unusable.
        usage = response.usage
        cost = cost_usd(self.model, usage.input_tokens, usage.output_tokens)
        if response.stop_reason == "refusal":
            raise LLMError("model declined the request", cost)
        if response.stop_reason == "max_tokens":
            raise LLMError("output cut off at max_tokens; JSON would be incomplete", cost)
        text = next((block.text for block in response.content if block.type == "text"), None)
        if text is None:
            raise LLMError("response contained no text block", cost)
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise LLMError(f"response was not valid JSON: {error}", cost) from error
        if not isinstance(data, dict):
            raise LLMError("expected a JSON object", cost)
        return LLMResponse(
            data=data,
            model=response.model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cost_usd=cost,
        )
