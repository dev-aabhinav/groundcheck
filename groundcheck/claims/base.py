"""Shared types for claim extractors, and the sentence units both extractors start from."""

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from groundcheck.claims.citations import (
    find_citations,
    is_citation_only,
    leading_citations_end,
    strip_citations,
)
from groundcheck.schemas import Claim, Span
from groundcheck.text import split_sentences


class SentenceUnit(BaseModel):
    """One sentence of the answer, with its citation markers separated out."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    span: Span  # where the sentence (including its markers) sits in the answer
    text: str  # sentence text without citation markers
    cited_source_ids: tuple[str, ...] = ()


def sentence_units(answer: str) -> list[SentenceUnit]:
    """Split an answer into sentences and attach citation markers to them.

    A marker placed after the full stop ("Glue is safe. [1]") becomes its own
    piece after splitting; it is merged into the sentence before it, so the
    citation is not lost.
    """
    units: list[SentenceUnit] = []
    for span in split_sentences(answer):
        piece = span.slice(answer)
        lead = leading_citations_end(piece)
        if lead and units and not is_citation_only(piece):
            # "[1] Next sentence.": give the leading markers to the previous
            # sentence and keep the rest as a sentence of its own.
            units[-1] = _with_markers(units[-1], piece[:lead], span.start + lead)
            rest = len(piece) - len(piece[lead:].lstrip())
            span = Span(start=span.start + rest, end=span.end)
            piece = span.slice(answer)
        if is_citation_only(piece) and units:
            units[-1] = _with_markers(units[-1], piece, span.end)
            continue
        units.append(
            SentenceUnit(
                span=span, text=strip_citations(piece), cited_source_ids=find_citations(piece)
            )
        )
    return units


def _with_markers(unit: SentenceUnit, markers: str, new_end: int) -> SentenceUnit:
    """The unit with extra cited ids and its span stretched to cover the markers."""
    merged = unit.cited_source_ids + tuple(
        i for i in find_citations(markers) if i not in unit.cited_source_ids
    )
    return unit.model_copy(
        update={"span": Span(start=unit.span.start, end=new_end), "cited_source_ids": merged}
    )


class ExtractionResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claims: tuple[Claim, ...]
    extractor: str  # which extractor actually produced the claims
    cost_usd: float = Field(default=0.0, ge=0.0)
    # Set when the LLM extractor could not be used and rules were used instead.
    fallback_reason: str | None = None
    # LLM items dropped because they pointed at a sentence that does not exist.
    invalid_items: int = Field(default=0, ge=0)


class ClaimExtractor(Protocol):
    name: str
    version: str

    def extract(self, answer: str) -> ExtractionResult: ...
