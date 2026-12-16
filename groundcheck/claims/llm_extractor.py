"""LLM extractor: split each sentence into atomic, self-contained claims.

The model sees the answer as numbered sentences and returns JSON:
{"claims": [{"sentence": 2, "claim": "..."}]}. We never ask the model for
character offsets: each claim's span is the span of the sentence number it
gives, which we computed ourselves. If anything goes wrong (no budget, API
error, refusal, invalid JSON) we fall back to the rule-based extractor, so a
check always gets claims.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from groundcheck.claims.base import ExtractionResult, sentence_units
from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.llm.base import LLMClient, LLMError
from groundcheck.schemas import Claim

SYSTEM_PROMPT = """\
You prepare AI-written answers for fact-checking. You receive an answer split \
into numbered sentences. Rewrite it as a list of atomic claims, each tagged \
with the number of the sentence it comes from.

A claim is a statement that a source document could support or contradict: \
facts, numbers, dates, names, descriptions of a place, product, person or \
event, steps of a procedure, and attributed opinions ("reviewers call the \
food fresh").

Rules:
1. Atomic: one fact per claim. Split "X was founded in 1990 in Paris" into \
"X was founded in 1990" and "X was founded in Paris". Split lists into one \
claim per item.
2. Self-contained: replace pronouns and vague references with what they \
refer to, using only the answer itself ("It opened in 1990" -> "The Blue \
Cafe opened in 1990").
3. Faithful: keep the answer's meaning and wording as far as possible. Never \
add facts, never correct the answer, never drop a qualifier such as a date, \
number or "about".
4. Skip sentences with nothing checkable: greetings, comments about the \
answer itself or its sources ("Based on the passages provided:" - but keep \
any claim that follows such a frame), questions, and the writer's own \
unattributed opinions or recommendations ("Overall, it is a great choice").
5. Write steps of a procedure as statements ("Sand the wall first" -> "The \
wall should be sanded first").

Return only the JSON object."""

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "sentence": {"type": "integer"},
                    "claim": {"type": "string"},
                },
                "required": ["sentence", "claim"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["claims"],
    "additionalProperties": False,
}


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sentence: int
    claim: str


class _Output(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claims: list[_Item]


def format_sentences(texts: list[str]) -> str:
    return "\n".join(f"[{i}] {text}" for i, text in enumerate(texts))


class LLMClaimExtractor:
    name = "llm"
    version = "2"  # 2: markers after a full stop attach to the sentence before (M6)

    def __init__(self, client: LLMClient, max_tokens: int = 4000) -> None:
        self.client = client
        self.max_tokens = max_tokens
        self.fallback = RuleBasedExtractor()

    def extract(self, answer: str) -> ExtractionResult:
        units = sentence_units(answer)
        if not units:  # nothing to send, nothing to pay for
            return ExtractionResult(claims=(), extractor=self.name)
        try:
            response = self.client.complete_json(
                system=SYSTEM_PROMPT,
                user=format_sentences([u.text for u in units]),
                schema=OUTPUT_SCHEMA,
                max_tokens=self.max_tokens,
            )
        except LLMError as error:
            return self._fall_back(answer, f"llm error: {error}", error.cost_usd)
        try:
            items = _Output.model_validate(response.data).claims
        except ValidationError as error:
            reason = f"invalid output: {error.error_count()} validation errors"
            return self._fall_back(answer, reason, response.cost_usd)

        claims: list[Claim] = []
        invalid = 0
        for item in items:
            text = " ".join(item.claim.split())
            # The schema guarantees an integer, not a valid one: check the range.
            if not 0 <= item.sentence < len(units) or not text:
                invalid += 1
                continue
            unit = units[item.sentence]
            claims.append(
                Claim(
                    id=f"c{len(claims)}",
                    text=text,
                    source_span=unit.span,
                    cited_source_ids=unit.cited_source_ids,
                )
            )
        return ExtractionResult(
            claims=tuple(claims),
            extractor=self.name,
            cost_usd=response.cost_usd,
            invalid_items=invalid,
        )

    def _fall_back(self, answer: str, reason: str, cost: float) -> ExtractionResult:
        result = self.fallback.extract(answer)
        return result.model_copy(update={"fallback_reason": reason, "cost_usd": cost})
