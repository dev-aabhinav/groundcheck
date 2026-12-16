"""The whole check, end to end: answer + sources in, CheckReport out (M6).

Newsroom analogy: one draft goes round the desk. Red pen underlines the
claims; for every claim the fact-checker reads every archive page on its own;
the archivist writes a card per page; the editor-in-chief writes the memo.

```
answer ──► claims ──► for each claim × each source: verify ──► claim verdict
                                                         ├──► citation status
sources ──────────────────────────────────────────────── └──► agreement ──► credibility
                                                                      └──► report: summary,
                                                                           weakest sources, fixes
```

One verification per (claim, source) pair feeds three things: the claim's
overall verdict, its citation status, and the agreement signal. Reading each
source alone is required to judge citations (ADR 0028), and reusing those
results for the overall verdict halves the model calls compared with also
reading all sources together. The trade-off: a claim that needs two sources
combined is not seen as supported (ADR 0030).
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass

from groundcheck import __version__
from groundcheck.citation_check import CitationStatus, ClaimCitations, SourceVerdict, check_claim
from groundcheck.claims.base import ClaimExtractor
from groundcheck.credibility import DISCLAIMER as CREDIBILITY_DISCLAIMER
from groundcheck.credibility import Level, agreement, score_source
from groundcheck.credibility.domains import host_of, site_of
from groundcheck.report import (
    CITATION_PRECISION_NOTE,
    GROUNDING_DISCLAIMER,
    CheckReport,
    ClaimReport,
    CredibilityReport,
    Fix,
    FixKind,
    Meta,
    ReasonLine,
    SourceReport,
    Summary,
    WeakSource,
)
from groundcheck.schemas import Claim, Label, Source
from groundcheck.verifiers.base import Verifier
from groundcheck.verifiers.cache import Cache, CachingVerifier

MAX_CLAIMS = 15  # each claim costs one verification per source
MAX_WEAK_SOURCES = 3


@dataclass(frozen=True)
class SourceInput:
    """A source as the API received it: text pasted or fetched, maybe a URL."""

    source: Source
    fetch_error: str | None = None


@dataclass
class Checker:
    extractor: ClaimExtractor
    verifier: Verifier
    cache: Cache | None = None
    max_claims: int = MAX_CLAIMS

    def check(self, answer: str, inputs: Sequence[SourceInput]) -> CheckReport:
        started = time.perf_counter()
        notes: list[str] = []
        # A per-request wrapper, so hit/miss counts belong to this check only.
        verifier: Verifier = self.verifier
        caching = CachingVerifier(self.verifier, self.cache) if self.cache is not None else None
        if caching is not None:
            verifier = caching

        extraction = self.extractor.extract(answer)
        if extraction.fallback_reason:
            notes.append(f"claim extraction fell back to rules: {extraction.fallback_reason}")
        claims = list(extraction.claims)
        if len(claims) > self.max_claims:
            notes.append(f"only the first {self.max_claims} of {len(claims)} claims were checked")
            claims = claims[: self.max_claims]

        # Unreadable sources stay in the report (with their error) but are not
        # verified against: an empty text can only ever say "not enough info".
        readable = [i.source for i in inputs if i.source.text.strip()]
        checked = [check_claim(c, readable, verifier) for c in claims]
        claim_reports = [_claim_report(c, cc) for c, cc in zip(claims, checked, strict=True)]
        cost = extraction.cost_usd + sum(
            v.result.cost_usd for cc in checked for v in cc.verdicts if v.result is not None
        )
        notes += sorted(
            {
                f"verifier fallback: {v.result.fallback_reason}"
                for cc in checked
                for v in cc.verdicts
                if v.result is not None and v.result.fallback_reason
            }
        )

        sources = _source_reports(inputs, claim_reports)
        n_citations = sum(len(cc.cited) for cc in checked)
        n_supporting = sum(1 for cc in checked for v in cc.cited if v.supports)
        supported = [r for r in claim_reports if r.supporting_source_ids]
        summary = Summary(
            n_claims=len(claim_reports),
            n_supported=sum(1 for r in claim_reports if r.label is Label.SUPPORTED),
            n_contradicted=sum(1 for r in claim_reports if r.label is Label.CONTRADICTED),
            n_not_enough_info=sum(1 for r in claim_reports if r.label is Label.NOT_ENOUGH_INFO),
            groundedness=len(supported) / len(claim_reports) if claim_reports else None,
            n_citations=n_citations,
            citation_precision=n_supporting / n_citations if n_citations else None,
            citation_recall=(
                sum(1 for r in supported if r.citation_status is CitationStatus.CORRECT)
                / len(supported)
                if supported
                else None
            ),
        )
        by_id = {s.id: s for s in sources}
        return CheckReport(
            summary=summary,
            claims=tuple(claim_reports),
            sources=tuple(sources),
            weakest_sources=weakest_sources(sources),
            fixes=fixes(claim_reports, by_id),
            meta=Meta(
                groundcheck_version=__version__,
                extractor=extraction.extractor,
                verifier=self.verifier.name,
                verifier_version=self.verifier.version,
                cost_usd=round(cost, 6),
                seconds=round(time.perf_counter() - started, 3),
                cache_hits=caching.hits if caching else 0,
                cache_misses=caching.misses if caching else 0,
                notes=tuple(notes),
            ),
            disclaimers=(GROUNDING_DISCLAIMER, CITATION_PRECISION_NOTE, CREDIBILITY_DISCLAIMER),
        )


def aggregate(verdicts: Sequence[SourceVerdict]) -> tuple[Label, float, SourceVerdict | None]:
    """One label per claim from its per-source verdicts.

    Supported if any source supports (the most confident one is the
    evidence); otherwise contradicted if any source contradicts; otherwise
    not enough info, with the lowest per-source confidence (the least sure
    "nothing here"). Disagreement between sources is reported separately.
    """
    results = [v for v in verdicts if v.result is not None]
    for label in (Label.SUPPORTED, Label.CONTRADICTED):
        hits = [v for v in results if v.result is not None and v.result.label is label]
        if hits:
            best = max(hits, key=lambda v: v.result.confidence if v.result else 0.0)
            assert best.result is not None
            return label, best.result.confidence, best
    if not results:
        return Label.NOT_ENOUGH_INFO, 1.0, None  # nothing to read: certain there is no support
    return Label.NOT_ENOUGH_INFO, min(v.result.confidence for v in results if v.result), None


def _claim_report(claim: Claim, checked: ClaimCitations) -> ClaimReport:
    label, confidence, evidence = aggregate(checked.verdicts)
    result = evidence.result if evidence else None
    return ClaimReport(
        id=claim.id,
        text=claim.text,
        span=claim.source_span,
        label=label,
        confidence=confidence,
        cited_source_ids=claim.cited_source_ids,
        citation_status=checked.status,
        supporting_source_ids=checked.supporting_source_ids,
        contradicting_source_ids=tuple(v.source_id for v in checked.verdicts if v.contradicts),
        evidence_source_id=evidence.source_id if evidence else None,
        quote=result.quote if result else None,
        rationale=result.rationale if result else None,
    )


def _source_reports(
    inputs: Sequence[SourceInput], claims: Sequence[ClaimReport]
) -> list[SourceReport]:
    supporting = {c.id: list(c.supporting_source_ids) for c in claims}
    # Only URL sources can be told apart as independent sites; pasted text
    # gets no agreement signal (we cannot know where it came from).
    sites = {i.source.id: site_of(host_of(i.source.url)) for i in inputs if i.source.url}
    agreeing = agreement(supporting, sites) if len(set(sites.values())) > 1 else {}
    reports = []
    for item in inputs:
        s = item.source
        score = score_source(s.url, s.text, agreeing_sites=agreeing.get(s.id))
        reports.append(
            SourceReport(
                id=s.id,
                url=s.url,
                title=s.title,
                fetch_error=item.fetch_error,
                credibility=CredibilityReport(
                    score=score.score,
                    level=score.level.value,
                    site_type=score.site_type.value,
                    reasons=tuple(
                        ReasonLine(signal=r.signal, points=r.points, detail=r.detail)
                        for r in score.reasons
                    ),
                ),
                cited_by=tuple(c.id for c in claims if s.id in c.cited_source_ids),
                supports=tuple(c.id for c in claims if s.id in c.supporting_source_ids),
            )
        )
    return reports


def weakest_sources(sources: Sequence[SourceReport]) -> tuple[WeakSource, ...]:
    """Sources with at least one concrete problem, worst first.

    Problems: unreadable, low credibility level, cited for claims it does not
    support. Ordered by number of problems, then by credibility score.
    """
    weak = []
    for s in sources:
        reasons = []
        if s.fetch_error:
            reasons.append(f"could not be read: {s.fetch_error}")
        if s.credibility.level == Level.LOW.value:
            reasons.append(
                f"low credibility ({s.credibility.site_type}, score {s.credibility.score})"
            )
        unbacked = [c for c in s.cited_by if c not in s.supports]
        if unbacked:
            reasons.append(f"cited for {len(unbacked)} claim(s) it does not support")
        if reasons:
            weak.append((len(reasons), s.credibility.score, s.id, tuple(reasons)))
    weak.sort(key=lambda w: (-w[0], w[1], w[2]))
    return tuple(WeakSource(source_id=w[2], reasons=w[3]) for w in weak[:MAX_WEAK_SOURCES])


def _short(text: str, limit: int = 80) -> str:
    return f"“{text}”" if len(text) <= limit else f"“{text[: limit - 1].rstrip()}…”"


def _refs(ids: Sequence[str]) -> str:
    return ", ".join(f"[{i}]" for i in ids)


def fixes(claims: Sequence[ClaimReport], sources: dict[str, SourceReport]) -> tuple[Fix, ...]:
    """Concrete edits, most serious first: a to-do list for whoever wrote the answer.

    Each rule reads only the claim's verdicts and statuses, so every fix can
    be traced to a line of the report.
    """
    items: list[tuple[int, Fix]] = []

    def add(rank: int, kind: FixKind, message: str, claim: str | None, source: str | None) -> None:
        items.append((rank, Fix(kind=kind, message=message, claim_id=claim, source_id=source)))

    for c in claims:
        q = _short(c.text)
        missing = [i for i in c.cited_source_ids if i not in sources]
        if c.label is Label.CONTRADICTED:
            add(
                0,
                FixKind.CONTRADICTED,
                f"{q} is contradicted by {_refs(c.contradicting_source_ids)}. "
                "Correct it or remove it.",
                c.id,
                c.contradicting_source_ids[0],
            )
        elif c.contradicting_source_ids:
            add(
                1,
                FixKind.SOURCES_DISAGREE,
                f"Sources disagree on {q}: {_refs(c.supporting_source_ids)} support it, "
                f"{_refs(c.contradicting_source_ids)} contradict it. Check which is right.",
                c.id,
                c.contradicting_source_ids[0],
            )
        for i in missing:
            add(2, FixKind.MISSING_SOURCE, f"{q} cites [{i}], but there is no source {i}.", c.id, i)
        if c.citation_status is CitationStatus.WRONG_SOURCE:
            wrong = [i for i in c.cited_source_ids if i in sources]
            if wrong:
                add(
                    2,
                    FixKind.WRONG_SOURCE,
                    f"Cite {_refs(c.supporting_source_ids)} instead of {_refs(wrong)} for {q}.",
                    c.id,
                    wrong[0],
                )
        elif c.citation_status is CitationStatus.UNSUPPORTED and c.label is not Label.CONTRADICTED:
            present = [i for i in c.cited_source_ids if i in sources]
            if present:
                unreadable = [i for i in present if sources[i].fetch_error]
                if unreadable:
                    add(
                        3,
                        FixKind.UNREADABLE_SOURCE,
                        f"{_refs(unreadable)} could not be read, so {q} could not be checked "
                        "against it. Paste the source text to check it.",
                        c.id,
                        unreadable[0],
                    )
                else:
                    add(
                        3,
                        FixKind.UNSUPPORTED_CITATION,
                        f"{_refs(present)} does not back {q}. Find a source that does, "
                        "or remove the claim.",
                        c.id,
                        present[0],
                    )
        elif (
            c.citation_status is CitationStatus.UNCITED_UNSUPPORTED
            and c.label is not Label.CONTRADICTED
        ):
            add(
                4,
                FixKind.NO_SUPPORT,
                f"No source backs {q}. Add a source or remove the claim.",
                c.id,
                None,
            )
        elif c.citation_status is CitationStatus.UNCITED_SUPPORTED:
            add(
                5,
                FixKind.ADD_CITATION,
                f"Add a citation to {_refs(c.supporting_source_ids)} for {q}.",
                c.id,
                c.supporting_source_ids[0],
            )
        if c.supporting_source_ids and all(
            sources[i].credibility.level == Level.LOW.value for i in c.supporting_source_ids
        ):
            kinds = sorted({sources[i].credibility.site_type for i in c.supporting_source_ids})
            add(
                6,
                FixKind.WEAK_SUPPORT,
                f"{q} rests only on {_refs(c.supporting_source_ids)} ({', '.join(kinds)}). "
                "Find a stronger source.",
                c.id,
                c.supporting_source_ids[0],
            )
    items.sort(key=lambda item: item[0])  # stable: claim order within each rank
    return tuple(fix for _, fix in items)
