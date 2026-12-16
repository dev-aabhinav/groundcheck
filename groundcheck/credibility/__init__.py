"""Source credibility: explainable signals about the kind of source.

domains: site type from the URL (rule lists, vendored satire list).
signals: satire cues, byline and date found in the page text.
scorer: adds the points up, keeps every reason, and carries the disclaimer.
"""

from groundcheck.credibility.domains import SiteType, classify
from groundcheck.credibility.scorer import (
    DISCLAIMER,
    CredibilityScore,
    Level,
    Reason,
    agreement,
    score_source,
)

__all__ = [
    "DISCLAIMER",
    "CredibilityScore",
    "Level",
    "Reason",
    "SiteType",
    "agreement",
    "classify",
    "score_source",
]
