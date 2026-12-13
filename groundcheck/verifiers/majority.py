"""Majority-class baseline: always answers "supported", whatever the evidence says.

It reads nothing, so any verifier must beat it. Its main use is to expose
misleading metrics: on RAGTruth, where most sentences are supported, it gets
high accuracy while catching zero problems. That is why macro-F1 and flag
recall, not accuracy, are the headline numbers.
"""

from collections.abc import Sequence

from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult


class MajorityVerifier:
    name = "majority"
    version = "1"

    def params(self) -> dict[str, object]:
        return {"label": Label.SUPPORTED.value}

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        # Confidence 1.0: it is always certain, which calibration metrics punish.
        return VerifierResult(label=Label.SUPPORTED, confidence=1.0)
