"""Small, dependency-free text utilities shared by several stages.

`split_sentences` is a deliberately simple rule-based splitter. In M1 it is
used once, to build the RAGTruth evaluation set (whose sentence spans are then
frozen in a manifest file, so later changes here cannot silently change the
benchmark). M2 uses it as the claim-extraction baseline.
"""

import re

from groundcheck.schemas import Span

# Words that end with a period but do not end a sentence ("Dr. Smith", "U.S. Army").
# Compared in lowercase, without the trailing period.
_ABBREVIATIONS = frozenset(
    {
        "mr",
        "mrs",
        "ms",
        "dr",
        "prof",
        "st",
        "jr",
        "sr",
        "inc",
        "ltd",
        "co",
        "corp",
        "vs",
        "etc",
        "no",
        "fig",
        "approx",
        "u.s",
        "u.k",
        "e.g",
        "i.e",
        "a.m",
        "p.m",
    }
)

# A sentence may end at . ! or ? (optionally followed by closing quotes or
# brackets) when the next character is whitespace.
_END = re.compile(r"[.!?][\"')\]]*(?=\s)")


def _is_abbreviation(text: str, period_index: int) -> bool:
    """True if the '.' at period_index ends an abbreviation, not a sentence."""
    # Walk back to the start of the word that the period belongs to.
    start = period_index
    while start > 0 and not text[start - 1].isspace():
        start -= 1
    word = text[start:period_index].lower().lstrip("(\"'")
    # A single letter ("J. Smith") or a known abbreviation.
    return (len(word) == 1 and word.isalpha()) or word in _ABBREVIATIONS


def _is_list_marker(line: str, piece_start: int, period_index: int) -> bool:
    """True if the '.' closes a list number at the start of a piece ("1. Sand")."""
    return line[piece_start:period_index].strip().isdigit()


def split_sentences(text: str) -> list[Span]:
    """Split text into sentence spans.

    Rules, in order:
    1. Line breaks always end a sentence (lists and headings are one per line).
    2. Inside a line, '.', '!' or '?' followed by whitespace ends a sentence,
       unless the '.' closes an abbreviation, an initial, or a list number
       at the start of the sentence ("1. Sand the wall").
    Returned spans exclude surrounding whitespace, and empty pieces are skipped.
    """
    spans: list[Span] = []
    line_start = 0
    for line in text.splitlines(keepends=True):
        piece_start = 0
        for match in _END.finditer(line):
            end_char = match.start()
            if line[end_char] == "." and (
                _is_abbreviation(line, end_char) or _is_list_marker(line, piece_start, end_char)
            ):
                continue
            _add_trimmed(spans, line, line_start, piece_start, match.end())
            piece_start = match.end()
        _add_trimmed(spans, line, line_start, piece_start, len(line))
        line_start += len(line)
    return spans


def _add_trimmed(spans: list[Span], line: str, offset: int, start: int, end: int) -> None:
    """Append [start, end) of `line` (shifted by `offset`) without outer whitespace."""
    piece = line[start:end]
    stripped = piece.strip()
    if not stripped:
        return
    leading = len(piece) - len(piece.lstrip())
    begin = offset + start + leading
    spans.append(Span(start=begin, end=begin + len(stripped)))


_WORD = re.compile(r"[a-z0-9]+")


def word_tokens(text: str) -> list[str]:
    """Lowercase alphanumeric tokens: 'U.S. in 2010!' -> ['u', 's', 'in', '2010']."""
    return _WORD.findall(text.lower())


# Very common words carry no evidence; counting them would make any two texts
# look related. A short hand-written list keeps every use of it transparent.
STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "of",
        "to",
        "in",
        "on",
        "at",
        "by",
        "for",
        "with",
        "from",
        "as",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "he",
        "she",
        "they",
        "his",
        "her",
        "their",
        "has",
        "have",
        "had",
        "do",
        "does",
        "did",
        "not",
        "no",
    }
)


_REAL_WORD = re.compile(r"[A-Za-z]{2,}")


def has_words(text: str) -> bool:
    """At least two words of two or more letters: false for "{", "},", "| 3 |".

    Used to skip passages that are only punctuation or markup (ADR 0034).
    ASCII letters only, like the rest of this module's English-first rules.
    """
    return len(_REAL_WORD.findall(text)) >= 2


def content_words(text: str) -> set[str]:
    """Distinct non-stopword tokens: 'The glue is in the pizza' -> {'glue', 'pizza'}."""
    return {t for t in word_tokens(text) if t not in STOPWORDS}


MIN_CLAIM_WORDS = 4  # shorter pieces are fragments ("Sure!"), not checkable claims


def is_claim_like(text: str) -> bool:
    """Cheap filter for pieces that cannot be claims: very short fragments and
    headings that end with a colon ("Here is a summary:")."""
    return len(word_tokens(text)) >= MIN_CLAIM_WORDS and not text.rstrip().endswith(":")
