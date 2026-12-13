"""Citation markers such as "[1]" or "[2, 3]" inside an answer.

AI search answers often cite sources with bracketed numbers. We record which
source ids a sentence cites (used by the citation check in M5) and remove the
markers from the claim text, since "[1]" is not part of the claim.
"""

import re

# "[1]", "[12]", "[1, 2]" (numbers only, so "[sic]" or "[Note]" are not citations)
_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?])")


def find_citations(text: str) -> tuple[str, ...]:
    """Cited source ids in order of first appearance, without duplicates."""
    ids: list[str] = []
    for match in _MARKER.finditer(text):
        for number in match.group(1).split(","):
            number = number.strip()
            if number not in ids:
                ids.append(number)
    return tuple(ids)


def strip_citations(text: str) -> str:
    """Remove markers and tidy the spacing they leave: 'Glue is safe [1].' -> 'Glue is safe.'"""
    text = _MARKER.sub("", text)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    return " ".join(text.split())


def is_citation_only(text: str) -> bool:
    """True for pieces like "[1]" or "[2][3]." that hold nothing but citations."""
    return bool(_MARKER.search(text)) and not strip_citations(text).strip(" .,;:")
