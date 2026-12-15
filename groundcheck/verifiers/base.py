"""The interface every verifier implements.

Desk analogy: whoever does the checking (a junior who just counts matching
words, the NLI fact-checker, or the senior editor) fills in the same verdict
slip. That lets the evaluation harness test any of them the same way.
"""

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from groundcheck.schemas import Label


class VerifierResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    label: Label
    confidence: float = Field(ge=0.0, le=1.0)
    # Which evidence text the decision rests on (index into the evidence
    # sequence) and the quote from it. None when nothing supports or contradicts.
    evidence_index: int | None = None
    quote: str | None = None
    # Money spent on this call (LLM tokens); 0 for local models.
    cost_usd: float = Field(default=0.0, ge=0.0)
    # Which verifier made the decision: in a cascade, the first or second stage.
    decided_by: str | None = None
    # A short human-readable reason (the LLM judge's sentence), shown in the UI.
    rationale: str | None = None
    # Set when a stage failed and a cheaper answer was used instead, e.g.
    # "llm error: timeout". None means everything ran as intended.
    fallback_reason: str | None = None


class Verifier(Protocol):
    """Structural interface: any class with these members is a Verifier.

    `Protocol` means no inheritance is needed (like a C++20 concept or Go
    interface): mypy checks that the class has the right shape.
    """

    name: str
    # Bumped whenever behaviour changes, so results and cache keys never mix
    # outputs from different versions.
    version: str

    def params(self) -> dict[str, object]:
        """Settings that affect outputs, recorded in every eval run."""
        ...

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult: ...
