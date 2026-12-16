"""The answer report: what the API returns for one check (M6, ADR 0030).

Newsroom analogy: the editor-in-chief's memo on one draft. A headline number
(how much of the draft the archive backs), the sentence-by-sentence verdicts,
a note on each archive page used, the weakest pages, and a to-do list for the
reporter ("cite page 3 here instead of page 2").

These are plain data models (frozen Pydantic), so the API can return them as
JSON and the database can store them as JSONB without a separate schema.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from groundcheck.citation_check import CitationStatus
from groundcheck.schemas import Label, Span

GROUNDING_DISCLAIMER = (
    "GroundCheck checks whether the answer's claims are supported by the sources "
    "given. It does not decide what is true: a supported claim can still be false "
    "if the source is wrong, and verdicts come from an automatic model that makes "
    "mistakes (see the measured accuracy in the project's evaluation)."
)
CITATION_PRECISION_NOTE = (
    "Citation precision and recall are estimates from the automatic verifier, which "
    "on a public benchmark accepted fewer citations than human judges did."
)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ClaimReport(_Frozen):
    id: str
    text: str
    span: Span  # where the claim's sentence sits in the answer
    label: Label
    confidence: float = Field(ge=0.0, le=1.0)
    cited_source_ids: tuple[str, ...]
    citation_status: CitationStatus
    supporting_source_ids: tuple[str, ...]
    contradicting_source_ids: tuple[str, ...]
    # The source and quote the verdict rests on (None for not enough info).
    evidence_source_id: str | None = None
    quote: str | None = None
    rationale: str | None = None  # LLM judge's reason, when it decided


class ReasonLine(_Frozen):
    signal: str
    points: int
    detail: str


class CredibilityReport(_Frozen):
    score: int = Field(ge=0, le=100)
    level: str
    site_type: str
    reasons: tuple[ReasonLine, ...]


class SourceReport(_Frozen):
    id: str
    url: str | None = None
    title: str | None = None
    fetch_error: str | None = None  # set when a URL could not be read
    credibility: CredibilityReport
    cited_by: tuple[str, ...]  # claim ids that cite this source
    supports: tuple[str, ...]  # claim ids this source supports


class WeakSource(_Frozen):
    source_id: str
    reasons: tuple[str, ...]


class FixKind(StrEnum):
    CONTRADICTED = "contradicted"
    SOURCES_DISAGREE = "sources_disagree"
    WRONG_SOURCE = "wrong_source"
    MISSING_SOURCE = "missing_source"
    UNSUPPORTED_CITATION = "unsupported_citation"
    NO_SUPPORT = "no_support"
    ADD_CITATION = "add_citation"
    WEAK_SUPPORT = "weak_support"
    UNREADABLE_SOURCE = "unreadable_source"


class Fix(_Frozen):
    """One concrete edit that would make the answer better grounded."""

    kind: FixKind
    message: str
    claim_id: str | None = None
    source_id: str | None = None


class Summary(_Frozen):
    n_claims: int
    n_supported: int
    n_contradicted: int
    n_not_enough_info: int
    # Share of claims some source supports; None when there are no claims.
    groundedness: float | None
    n_citations: int
    citation_precision: float | None
    citation_recall: float | None


class Meta(_Frozen):
    groundcheck_version: str
    extractor: str
    verifier: str
    verifier_version: str
    cost_usd: float
    seconds: float
    cache_hits: int
    cache_misses: int
    notes: tuple[str, ...] = ()  # fallbacks and truncations, in words


class CheckReport(_Frozen):
    summary: Summary
    claims: tuple[ClaimReport, ...]
    sources: tuple[SourceReport, ...]
    weakest_sources: tuple[WeakSource, ...]
    fixes: tuple[Fix, ...]
    meta: Meta
    disclaimers: tuple[str, ...]
