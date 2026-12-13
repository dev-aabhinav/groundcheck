"""LLM layer tests. No network: the SDK client is replaced by a fake."""

from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2
import pytest

from groundcheck.llm.anthropic_client import AnthropicClient
from groundcheck.llm.base import LLMError
from groundcheck.llm.pricing import cost_usd


def test_cost_from_token_counts() -> None:
    # 1M input tokens at $0.10 + 1M output tokens at $0.50
    assert cost_usd("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert cost_usd("claude-haiku-5-5", 2_000, 500) == pytest.approx(0.00045)


def test_unknown_model_has_no_silent_zero_cost() -> None:
    with pytest.raises(KeyError):
        cost_usd("some-new-model", 10, 10)


class FakeMessages:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response, self.error = response, error
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def fake_response(text: str | None, stop_reason: str = "end_turn") -> SimpleNamespace:
    content = [SimpleNamespace(type="text", text=text)] if text is not None else []
    return SimpleNamespace(
        content=content,
        stop_reason=stop_reason,
        model="claude-haiku-5-5",
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
    )


def client_with(messages: FakeMessages) -> AnthropicClient:
    client = AnthropicClient(api_key="test-key")
    client._client = SimpleNamespace(messages=messages)  # type: ignore[assignment]
    return client


SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}


def test_success_parses_json_and_reports_cost() -> None:
    messages = FakeMessages(fake_response('{"ok": true}'))
    result = client_with(messages).complete_json(
        system="sys", user="hi", schema=SCHEMA, max_tokens=100
    )
    assert result.data == {"ok": True}
    assert (result.input_tokens, result.output_tokens) == (1000, 200)
    assert result.cost_usd == pytest.approx(cost_usd("claude-haiku-5-5", 1000, 200))
    sent = messages.calls[0]
    assert sent["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert sent["output_config"]["effort"] == "low"
    assert sent["system"] == "sys" and sent["max_tokens"] == 100


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (fake_response('{"ok": true}', stop_reason="refusal"), "declined"),
        (fake_response('{"ok": tr', stop_reason="max_tokens"), "max_tokens"),
        (fake_response("not json"), "not valid JSON"),
        (fake_response("[1, 2]"), "JSON object"),
        (fake_response(None), "no text block"),
    ],
)
def test_unusable_responses_raise_llm_error(response: SimpleNamespace, message: str) -> None:
    with pytest.raises(LLMError, match=message) as info:
        client_with(FakeMessages(response)).complete_json(
            system="s", user="u", schema=SCHEMA, max_tokens=10
        )
    # The tokens were still billed, and the error carries that cost.
    assert info.value.cost_usd == pytest.approx(cost_usd("claude-haiku-5-5", 1000, 200))


def test_sdk_errors_become_llm_error() -> None:
    error = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://example.invalid"))
    with pytest.raises(LLMError, match="API error"):
        client_with(FakeMessages(error=error)).complete_json(
            system="s", user="u", schema=SCHEMA, max_tokens=10
        )


def test_model_without_price_is_rejected_at_construction() -> None:
    with pytest.raises(KeyError):
        AnthropicClient(api_key="k", model="unpriced-model")
