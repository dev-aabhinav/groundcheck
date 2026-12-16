"""Request and response bodies of the HTTP API.

Limits are part of the contract: they keep one request's cost bounded
(claims x sources model calls) and are listed in docs/API.md.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from groundcheck.report import CheckReport

MAX_ANSWER_CHARS = 5_000
MAX_SOURCES = 5
MAX_SOURCE_CHARS = 50_000


class SourceIn(BaseModel):
    """A source: its text, its URL, or both.

    With text, the text is checked and the URL is only used for credibility.
    With a URL alone, the API fetches the page (robots.txt respected).
    """

    model_config = ConfigDict(extra="forbid")

    url: HttpUrl | None = None
    text: str | None = Field(default=None, max_length=MAX_SOURCE_CHARS)
    title: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _needs_text_or_url(self) -> SourceIn:
        if self.url is None and not (self.text and self.text.strip()):
            raise ValueError("each source needs a url or a non-empty text")
        return self


class CheckRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "answer": "The cafe is in Paris. [1] It serves only vegan food. [1]",
                    "sources": [{"text": "The cafe, in Paris, is known for its steak frites."}],
                }
            ]
        },
    )

    answer: str = Field(min_length=1, max_length=MAX_ANSWER_CHARS)
    # Source i (counting from 1) is what "[i]" in the answer refers to.
    sources: list[SourceIn] = Field(min_length=1, max_length=MAX_SOURCES)


class CheckResponse(BaseModel):
    # Share id for GET /checks/{id}; None if the check could not be saved.
    id: str | None
    report: CheckReport


class SavedCheck(BaseModel):
    id: str
    created_at: str
    answer: str
    report: dict[str, Any]


class Ready(BaseModel):
    status: str
    redis: str
    postgres: str
    verifier: str
    llm_enabled: bool
    demo_mode: bool
    spent_today_usd: float
    daily_budget_usd: float
