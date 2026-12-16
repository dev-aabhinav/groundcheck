"""Citation check: does the source an answer cites for a sentence support it? (M5)

Desk analogy: checking the footnotes. A sentence can be right but footnoted to
the wrong archive page, footnoted to a page that says nothing about it, or not
footnoted at all although the archive backs it. Each case needs a different
fix, so each gets its own status.

For every claim we ask the verifier about each source on its own, then:

| Status | Cited? | A cited source supports? | Another source supports? |
|---|---|---|---|
| correct | yes | yes | (any) |
| wrong_source | yes | no | yes |
| unsupported | yes | no | no |
| uncited_supported | no | – | yes |
| uncited_unsupported | no | – | no |

Answer-level scores (the definitions from the project brief):
- citation precision = citations whose source supports the claim / all citations
- citation recall = supported claims with at least one supporting citation /
  claims that some source supports

A citation to a number with no matching source counts as a citation that does
not support (it points nowhere). Contradiction is reported separately, since a
cited source that says the opposite is worse than one that is silent.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from groundcheck.schemas import Claim, Label, Source
from groundcheck.verifiers.base import Verifier, VerifierResult


class CitationStatus(StrEnum):
    CORRECT = "correct"
    WRONG_SOURCE = "wrong_source"
    UNSUPPORTED = "unsupported"
    UNCITED_SUPPORTED = "uncited_supported"
    UNCITED_UNSUPPORTED = "uncited_unsupported"


@dataclass(frozen=True)
class SourceVerdict:
    source_id: str
    cited: bool
    result: VerifierResult | None  # None: the claim cites a source id that does not exist

    @property
    def supports(self) -> bool:
        return self.result is not None and self.result.label is Label.SUPPORTED

    @property
    def contradicts(self) -> bool:
        return self.result is not None and self.result.label is Label.CONTRADICTED


@dataclass(frozen=True)
class ClaimCitations:
    claim_id: str
    status: CitationStatus
    verdicts: tuple[SourceVerdict, ...]  # cited sources first, then the others

    @property
    def cited(self) -> tuple[SourceVerdict, ...]:
        return tuple(v for v in self.verdicts if v.cited)

    @property
    def supporting_source_ids(self) -> tuple[str, ...]:
        return tuple(v.source_id for v in self.verdicts if v.supports)

    @property
    def contradicting_cited_ids(self) -> tuple[str, ...]:
        return tuple(v.source_id for v in self.cited if v.contradicts)


@dataclass(frozen=True)
class CitationReport:
    claims: tuple[ClaimCitations, ...]
    n_citations: int
    n_supporting_citations: int
    n_supported_claims: int  # some source supports the claim
    n_supported_claims_correctly_cited: int

    @property
    def citation_precision(self) -> float | None:
        """None when the answer cites nothing (precision is undefined, not 0 or 1)."""
        return self.n_supporting_citations / self.n_citations if self.n_citations else None

    @property
    def citation_recall(self) -> float | None:
        if not self.n_supported_claims:
            return None
        return self.n_supported_claims_correctly_cited / self.n_supported_claims


def check_claim(claim: Claim, sources: Sequence[Source], verifier: Verifier) -> ClaimCitations:
    by_id = {s.id: s for s in sources}
    cited_ids = list(dict.fromkeys(claim.cited_source_ids))  # unique, in order
    verdicts = [
        SourceVerdict(
            sid,
            cited=True,
            result=verifier.verify(claim.text, [by_id[sid].text]) if sid in by_id else None,
        )
        for sid in cited_ids
    ]
    verdicts += [
        SourceVerdict(s.id, cited=False, result=verifier.verify(claim.text, [s.text]))
        for s in sources
        if s.id not in cited_ids
    ]
    cited_support = any(v.supports for v in verdicts if v.cited)
    other_support = any(v.supports for v in verdicts if not v.cited)
    if cited_ids:
        if cited_support:
            status = CitationStatus.CORRECT
        elif other_support:
            status = CitationStatus.WRONG_SOURCE
        else:
            status = CitationStatus.UNSUPPORTED
    else:
        status = (
            CitationStatus.UNCITED_SUPPORTED
            if other_support
            else CitationStatus.UNCITED_UNSUPPORTED
        )
    return ClaimCitations(claim.id, status, tuple(verdicts))


def check_citations(
    claims: Sequence[Claim], sources: Sequence[Source], verifier: Verifier
) -> CitationReport:
    """Costs len(claims) x len(sources) verifier calls: fine for the handful of
    sources an answer cites; the API caps the number of sources (M6)."""
    checked = tuple(check_claim(c, sources, verifier) for c in claims)
    n_citations = sum(len(c.cited) for c in checked)
    n_supporting = sum(1 for c in checked for v in c.cited if v.supports)
    supported = [c for c in checked if c.supporting_source_ids]
    return CitationReport(
        claims=checked,
        n_citations=n_citations,
        n_supporting_citations=n_supporting,
        n_supported_claims=len(supported),
        n_supported_claims_correctly_cited=sum(
            1 for c in supported if c.status is CitationStatus.CORRECT
        ),
    )
