"""Core data models shared by every pipeline stage.

Fact-checking desk analogy: these are the standard forms the desk uses.
A Claim is one statement underlined in red pen, a Passage is a page pulled
from the archive, and a Verdict is the fact-checker's signed note on the claim.
Every stage reads and writes these same forms, so stages can be swapped
(for example one verifier for another) without changing their neighbours.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Label(StrEnum):
    """The three possible outcomes of checking one claim against its evidence.

    StrEnum (not plain Enum) so each member *is* a string: it serialises to
    JSON as "supported" with no custom encoder, and compares equal to "supported".
    """

    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    NOT_ENOUGH_INFO = "not_enough_info"


class _Frozen(BaseModel):
    # frozen=True makes instances immutable and hashable: a claim cannot be
    # edited by accident halfway through the pipeline, and it can be used as a
    # cache key or put in a set. extra="forbid" rejects misspelt field names
    # instead of silently ignoring them.
    model_config = ConfigDict(frozen=True, extra="forbid")


class Span(_Frozen):
    """A half-open character range [start, end) into a piece of text.

    Half-open, like Python slicing and C++ iterators: text[start:end] is the
    exact substring, and end - start is its length.
    """

    start: int = Field(ge=0)
    end: int = Field(ge=0)

    @model_validator(mode="after")
    def _end_not_before_start(self) -> "Span":
        # An empty span (start == end) is allowed; a negative-length one is a bug.
        if self.end < self.start:
            raise ValueError(f"span end ({self.end}) is before start ({self.start})")
        return self

    def slice(self, text: str) -> str:
        """Return the substring this span points at."""
        return text[self.start : self.end]


class Claim(_Frozen):
    """One atomic, checkable statement taken from an answer."""

    id: str
    text: str = Field(min_length=1)
    # Where the claim came from in the original answer, so the UI can
    # highlight the exact sentence. A claim rewritten by an LLM may not be a
    # verbatim substring, but its source span always is.
    source_span: Span
    # Source ids the answer explicitly cited for this sentence (e.g. "[1]").
    # Empty means the sentence had no citation.
    cited_source_ids: tuple[str, ...] = ()


class Source(_Frozen):
    """A document the answer relied on: a web page or pasted text."""

    id: str
    text: str
    url: str | None = None
    title: str | None = None


class Passage(_Frozen):
    """A chunk of a source small enough to compare against a single claim."""

    id: str
    source_id: str
    text: str = Field(min_length=1)
    # Where this passage sits inside its source's text.
    span: Span


class Verdict(_Frozen):
    """The result of checking one claim."""

    claim_id: str
    label: Label
    # Probability-like confidence in `label`, in [0, 1]. Calibration (M1) checks
    # whether "0.8" really means right about 80% of the time.
    confidence: float = Field(ge=0.0, le=1.0)
    # The passage the verifier relied on, and the exact quote from it, so a
    # human can check the judgment. None when the label is NOT_ENOUGH_INFO.
    evidence_passage_id: str | None = None
    evidence_quote: str | None = None
    # Which verifier produced this ("nli", "llm_judge", "cascade", ...).
    verifier: str
