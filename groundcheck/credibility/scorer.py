"""An explainable credibility score per source: points with reasons.

Newsroom analogy: the archive card stapled to each cutting. It lists the
facts the archivist noticed ("government site: +30", "says it is satire:
-30") and a total. Anyone can recompute the total by hand.

What the score is NOT: a verdict on whether a page or publisher is right.
It describes the *kind* of source and a few visible signs. A government page
can be wrong and a forum post can be right; the claim check (NLI) is what
looks at the content. See docs/CREDIBILITY.md for every weight and why.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from groundcheck.credibility import domains, signals
from groundcheck.credibility.domains import SiteType

DISCLAIMER = (
    "Credibility is a rough signal about the kind of source (for example a "
    "government site, a news organisation, a forum or a satire site), built "
    "from simple published rules. It is not a judgement of whether this page "
    "or publisher is accurate, and a high score does not make a claim true."
)

NEUTRAL = 50  # the score of a source we know nothing about

# Points added to NEUTRAL for each site type. Ordered by how much editorial
# process the *kind* of site usually has before something is published.
SITE_TYPE_POINTS: dict[SiteType, int] = {
    SiteType.OFFICIAL: 30,
    SiteType.ACADEMIC: 25,
    SiteType.ENCYCLOPEDIA: 20,
    SiteType.NEWS: 20,
    SiteType.OTHER: 0,
    SiteType.BLOG: -10,
    SiteType.FORUM: -15,
    SiteType.SOCIAL_MEDIA: -20,
    SiteType.SATIRE: -40,
}
SATIRE_CUE_POINTS = -30  # the page calls itself satire (applied once)
AUTHOR_POINTS = 5  # a named author someone can be held to
DATE_POINTS = 5  # a date, so the reader can judge if it is out of date
AGREEMENT_POINTS = 5  # per other independent site that supports the same claim
AGREEMENT_CAP = 2  # at most +10: agreement is evidence of consensus, not truth

HIGH_AT = 70  # score >= 70 -> high
MEDIUM_AT = 40  # 40..69 -> medium; below 40 -> low


class Level(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(frozen=True, slots=True)
class Reason:
    """One line on the archive card: which signal, how many points, why."""

    signal: str
    points: int
    detail: str


@dataclass(frozen=True, slots=True)
class CredibilityScore:
    score: int  # 0..100
    level: Level
    site_type: SiteType
    reasons: tuple[Reason, ...]
    disclaimer: str = DISCLAIMER


def level_for(score: int) -> Level:
    if score >= HIGH_AT:
        return Level.HIGH
    return Level.MEDIUM if score >= MEDIUM_AT else Level.LOW


def score_source(
    url: str | None,
    text: str = "",
    *,
    author: str | None = None,
    published: str | None = None,
    agreeing_sites: int | None = None,
    today: date | None = None,
) -> CredibilityScore:
    """Score one source and list every reason.

    author/published: metadata if the caller has it (e.g. from HTML meta
    tags); otherwise they are looked for in the text.
    agreeing_sites: how many *other* sites support the same claims as this
    source (see agreement()); None when not computed, e.g. a single source.
    """
    reasons: list[Reason] = []

    if url:
        site = domains.classify(url)
        site_type, rule = site.site_type, site.rule
    else:
        site_type, rule = SiteType.OTHER, "pasted text with no URL: site type unknown"
    reasons.append(Reason("site type", SITE_TYPE_POINTS[site_type], f"{site_type}: {rule}"))

    if cues := signals.satire_cues(text):
        quoted = "; ".join(f'"{c}"' for c in cues[:2])
        reasons.append(Reason("satire cue", SATIRE_CUE_POINTS, f"the page says {quoted}"))

    author = author or signals.find_author(text)
    if author:
        reasons.append(Reason("author", AUTHOR_POINTS, f"named author: {author}"))
    else:
        reasons.append(Reason("author", 0, "no author found"))

    published = published or signals.find_date(text, today=today)
    if published:
        reasons.append(Reason("date", DATE_POINTS, f"dated: {published}"))
    else:
        reasons.append(Reason("date", 0, "no date found"))

    if agreeing_sites is not None:
        counted = min(agreeing_sites, AGREEMENT_CAP)
        detail = (
            f"{agreeing_sites} other independent site(s) support the same claims"
            if agreeing_sites
            else "no other independent site supports the same claims"
        )
        reasons.append(Reason("agreement", counted * AGREEMENT_POINTS, detail))

    total = NEUTRAL + sum(r.points for r in reasons)
    score = max(0, min(100, total))
    return CredibilityScore(score, level_for(score), site_type, tuple(reasons))


def agreement(
    supporting: Mapping[str, Sequence[str]], site_by_source: Mapping[str, str]
) -> dict[str, int]:
    """For each source, how many other *sites* support a claim it supports.

    supporting: claim id -> ids of the sources whose verdict for that claim
    is "supported" (from the citation check). site_by_source: source id ->
    registrable domain (domains.site_of). Two pages on the same site count as
    one voice, so copying within a site cannot inflate agreement.

    The count is the maximum over the source's claims, not the sum: one
    claim backed by two other sites is "agreement from 2 sites".
    """
    result = {source_id: 0 for source_id in site_by_source}
    for source_ids in supporting.values():
        sites = {site_by_source[s] for s in source_ids if s in site_by_source}
        for s in source_ids:
            if s in site_by_source:
                others = len(sites - {site_by_source[s]})
                result[s] = max(result[s], others)
    return result
