"""Signals read from a page's own text: satire cues, a byline, a date.

Newsroom analogy: the archivist skims the cutting itself. Does it say
"satire" in the footer? Is there a byline? Is it dated?

Each detector returns the exact matched text, so the score can quote it as
its reason. They are regular expressions, not models: cheap, predictable,
and easy to argue about in a code review. Their blind spots are listed in
docs/CREDIBILITY.md.
"""

from __future__ import annotations

import re
from datetime import date

# Phrases a satire site uses to label itself. Only self-descriptions count:
# a news story *about* satire ("the satire show won an award") must not
# trigger, so bare words like "satire" or "parody" are not on this list.
SATIRE_CUES = (
    r"\bthis (?:article|story|site|website|post) is (?:a work of )?(?:satire|satirical|parody)\b",
    r"\b(?:is|are) (?:a )?satirical (?:news )?(?:site|website|publication|newspaper)\b",
    r"\bsatire (?:site|website|news site|publication|newspaper)\b",
    r"\bparody (?:site|website|news site|account)\b",
    r"\bfor entertainment purposes only\b",
    r"\b(?:all )?(?:articles|stories|news) (?:on this site )?(?:are|is) (?:purely )?fictional\b",
    r"\bnot to be taken seriously\b",
    r"\bfake news for entertainment\b",
)
_SATIRE = [re.compile(p, re.IGNORECASE) for p in SATIRE_CUES]

# "By Jane Smith" / "Written by J. Smith" / "Author: Jane Smith" near a line
# start. Two to four capitalised words, so "By clicking here" does not count.
_WORD = r"[A-Z](?:[a-zA-Z'\-]+\.?|\.)"  # "Smith", "St.", or an initial "Q."
_NAME = rf"{_WORD}(?:[ \t]+{_WORD}){{1,3}}"  # 2-4 words on the byline's own line
_AUTHOR = re.compile(
    rf"(?m)^\s*(?:(?:written|reported|posted)\s+)?(?:by|author:)\s+({_NAME})\b",
    re.IGNORECASE,
)

_MONTHS = (
    "january|february|march|april|may|june|july|august|september|october|november|december"
    "|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)
_DATES = [
    re.compile(r"\b((?:19|20)\d\d)-(\d\d)-(\d\d)\b"),  # 2024-03-05
    re.compile(rf"\b(?:{_MONTHS})\.?\s+\d{{1,2}},?\s+((?:19|20)\d\d)\b", re.IGNORECASE),
    re.compile(rf"\b\d{{1,2}}\s+(?:{_MONTHS})\.?,?\s+((?:19|20)\d\d)\b", re.IGNORECASE),
]


def satire_cues(text: str) -> list[str]:
    """Every satire self-description found, as the matched text."""
    return [m.group(0) for pattern in _SATIRE if (m := pattern.search(text))]


def find_author(text: str, head_chars: int = 2000) -> str | None:
    """A byline near the top of the page, if there is one.

    Only the start of the page is searched: bylines sit under the headline,
    and a "by" deeper in the body is usually prose.
    """
    match = _AUTHOR.search(text[:head_chars])
    if match is None:
        return None
    # The pattern ignores case for "By", which also loosens the name group;
    # insist the name really starts with capitals.
    name = match.group(1)
    return name if all(w[0].isupper() for w in name.split()) else None


def find_date(text: str, head_chars: int = 2000, today: date | None = None) -> str | None:
    """The first plausible publication date near the top, as written.

    A year in the future (relative to today) is ignored as probably not a
    publication date.
    """
    this_year = (today or date.today()).year
    head = text[:head_chars]
    found: list[tuple[int, str]] = []
    for pattern in _DATES:
        for m in pattern.finditer(head):
            if int(m.group(1)) <= this_year:
                found.append((m.start(), m.group(0)))
                break
    return min(found)[1] if found else None
