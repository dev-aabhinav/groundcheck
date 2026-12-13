"""Baseline verifier: how many of the claim's words appear in the evidence?

This is the "junior who only counts matching words". It cannot detect
contradictions at all ("Paris is not in France" shares every word with
"Paris is in France"), and that is the point: it is the floor that every real
verifier must clearly beat.
"""

from collections.abc import Sequence

from groundcheck.schemas import Label
from groundcheck.text import word_tokens
from groundcheck.verifiers.base import VerifierResult

# Very common words carry no evidence; counting them would make every claim
# look supported. A short hand-written list keeps the baseline transparent.
STOPWORDS = frozenset(
    [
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
    ]
)


def content_words(text: str) -> set[str]:
    return {t for t in word_tokens(text) if t not in STOPWORDS}


class WordOverlapVerifier:
    name = "word_overlap"
    version = "1"

    def __init__(self, threshold: float = 0.5) -> None:
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold must be in [0, 1]")
        self.threshold = threshold

    def params(self) -> dict[str, object]:
        return {"threshold": self.threshold}

    def overlap(self, claim: str, evidence: Sequence[str]) -> tuple[float, int | None]:
        """Share of claim content words found in the evidence (all texts pooled),
        and the index of the single evidence text that covers the most words."""
        claim_words = content_words(claim)
        if not claim_words or not evidence:
            return 0.0, None
        per_text = [content_words(text) for text in evidence]
        pooled = set().union(*per_text)
        best = max(range(len(evidence)), key=lambda i: len(claim_words & per_text[i]))
        return len(claim_words & pooled) / len(claim_words), best

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        score, best = self.overlap(claim, evidence)
        if score >= self.threshold:
            return VerifierResult(
                label=Label.SUPPORTED,
                confidence=score,
                evidence_index=best,
                quote=evidence[best] if best is not None else None,
            )
        # Below the threshold we only say "not enough info": word counting has
        # no way to tell "says the opposite" from "does not mention it".
        return VerifierResult(label=Label.NOT_ENOUGH_INFO, confidence=1.0 - score)
