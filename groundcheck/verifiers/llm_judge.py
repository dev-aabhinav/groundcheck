"""LLM judge: a large language model reads the claim and the selected passages
and gives a verdict with a one-sentence reason (ADR 0013, ADR 0027).

Desk analogy: the senior editor. Slower and paid by the hour, so only the
cases the fact-checker is unsure about reach their desk (see cascade.py).
They understand paraphrase and multi-step reasoning that the NLI model
misses, but they can also be overconfident, so their answer is validated
like any other untrusted input.

As in the claim extractor, the model never writes offsets or quotes that we
trust: it names a passage *number*, and the quote is our own passage text.
"""

from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from groundcheck.llm.base import LLMClient, LLMError
from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult
from groundcheck.verifiers.evidence import EvidenceSelector, Selected

SYSTEM_PROMPT = """\
You check whether a claim is backed by the evidence passages you are given. \
Use only the passages, never your own knowledge: a claim that is true in the \
world but not stated in the passages is "not_enough_info".

Labels:
- "supported": the passages state or directly imply every part of the claim, \
including numbers, dates, names and qualifiers.
- "contradicted": the passages state something that cannot be true at the \
same time as the claim.
- "not_enough_info": the passages neither back nor contradict the claim, or \
back only part of it.

Also return:
- "passage": the number of the one passage that best supports or contradicts \
the claim, or -1 for not_enough_info;
- "confidence": "high", "medium" or "low";
- "reason": one short sentence that refers to what the passage says.

Return only the JSON object."""

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "enum": [label.value for label in Label]},
        "passage": {"type": "integer"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "reason": {"type": "string"},
    },
    "required": ["label", "passage", "confidence", "reason"],
    "additionalProperties": False,
}

# Words, not probabilities: LLMs are poor at stating calibrated numbers. These
# fixed values make the scale explicit; how well they match reality is
# measured as ECE once the judge is run (not measured yet).
CONFIDENCE = {"high": 0.9, "medium": 0.7, "low": 0.5}


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: Label
    passage: int
    confidence: Literal["high", "medium", "low"]
    reason: str


def format_prompt(claim: str, selected: Sequence[Selected]) -> str:
    passages = "\n".join(f"[{i}] {s.text}" for i, s in enumerate(selected))
    return f"Claim: {claim}\n\nPassages:\n{passages}"


class LLMJudgeVerifier:
    name = "llm_judge"
    version = "1"

    def __init__(self, client: LLMClient, selector: EvidenceSelector, max_tokens: int = 400):
        self.client = client
        self.selector = selector
        self.max_tokens = max_tokens

    def params(self) -> dict[str, object]:
        return {"model": self.client.model, "max_tokens": self.max_tokens, **self.selector.params()}

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        selected = self.selector.select(claim, evidence)
        if not selected:  # nothing to read: no call, no cost
            return VerifierResult(label=Label.NOT_ENOUGH_INFO, confidence=1.0, decided_by=self.name)
        try:
            response = self.client.complete_json(
                system=SYSTEM_PROMPT,
                user=format_prompt(claim, selected),
                schema=OUTPUT_SCHEMA,
                max_tokens=self.max_tokens,
            )
        except LLMError as error:
            return self._failed(f"llm error: {error}", error.cost_usd)
        try:
            out = _Output.model_validate(response.data)
        except ValidationError as error:
            return self._failed(f"invalid output: {error.error_count()} errors", response.cost_usd)

        # The schema guarantees an integer, not a valid one: check the range.
        # A verdict that names no valid passage keeps its label but no quote.
        passage = selected[out.passage] if 0 <= out.passage < len(selected) else None
        if out.label is Label.NOT_ENOUGH_INFO:
            passage = None
        return VerifierResult(
            label=out.label,
            confidence=CONFIDENCE[out.confidence],
            evidence_index=passage.evidence_index if passage else None,
            quote=passage.text if passage else None,
            cost_usd=response.cost_usd,
            decided_by=self.name,
            rationale=" ".join(out.reason.split()) or None,
        )

    def _failed(self, reason: str, cost: float) -> VerifierResult:
        """Alone, a failed judge can only say it does not know (confidence 0).
        In the cascade, the NLI verdict is used instead."""
        return VerifierResult(
            label=Label.NOT_ENOUGH_INFO,
            confidence=0.0,
            cost_usd=cost,
            decided_by=self.name,
            fallback_reason=reason,
        )
