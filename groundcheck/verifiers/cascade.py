"""Cascade: the cheap verifier decides when it is sure; otherwise the expensive
one is asked (ADR 0027).

Desk analogy: the fact-checker signs off on clear cases and passes only the
doubtful ones to the senior editor. If the editor cannot be reached (no
budget, API down), the fact-checker's verdict stands and the slip says so.

Why confidence is the switch: a well-calibrated confidence means "80% sure"
is right about 80% of the time, so low confidence marks exactly the claims
where a second opinion is worth paying for. How many claims that sends to the
LLM is measured on dev (eval/tune_nli.py); whether the second opinion is
better is not measured yet (it needs paid calls).
"""

from collections.abc import Sequence

from groundcheck.verifiers.base import Verifier, VerifierResult


class CascadeVerifier:
    name = "cascade"
    version = "1"

    def __init__(self, first: Verifier, second: Verifier, escalate_below: float) -> None:
        if not 0.0 <= escalate_below <= 1.0:
            raise ValueError("escalate_below must be in [0, 1]")
        self.first = first
        self.second = second
        self.escalate_below = escalate_below

    def params(self) -> dict[str, object]:
        return {
            "escalate_below": self.escalate_below,
            "first": {"name": self.first.name, **self.first.params()},
            "second": {"name": self.second.name, **self.second.params()},
        }

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        first = self.first.verify(claim, evidence)
        if first.confidence >= self.escalate_below:
            return first
        second = self.second.verify(claim, evidence)
        cost = first.cost_usd + second.cost_usd
        if second.fallback_reason is not None:
            # The second stage failed: keep the first verdict, record why.
            return first.model_copy(
                update={"cost_usd": cost, "fallback_reason": second.fallback_reason}
            )
        return second.model_copy(update={"cost_usd": cost})
