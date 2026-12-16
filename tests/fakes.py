"""Small fakes shared by several test files: no models, every result predictable."""

from collections.abc import Sequence

from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult


class KeywordVerifier:
    """Supported if the evidence contains the claim's last word; contradicted if
    it contains "not " + that word. Enough to drive every status by hand."""

    name, version = "keyword", "1"

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def params(self) -> dict[str, object]:
        return {}

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        self.calls.append((claim, tuple(evidence)))
        word = claim.rstrip(".").split()[-1].lower()
        text = " ".join(evidence).lower()
        if f"not {word}" in text:
            return VerifierResult(label=Label.CONTRADICTED, confidence=0.9)
        if word in text:
            return VerifierResult(label=Label.SUPPORTED, confidence=0.9)
        return VerifierResult(label=Label.NOT_ENOUGH_INFO, confidence=0.9)
