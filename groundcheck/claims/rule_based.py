"""Baseline extractor: every claim-like sentence is one claim.

Free, instant and deterministic, so it is also the fallback whenever the LLM
extractor cannot run. Its weakness is atomicity: a sentence with three facts
becomes one claim, and one unsupported fact hides behind two supported ones.
"""

from groundcheck.claims.base import ExtractionResult, sentence_units
from groundcheck.schemas import Claim
from groundcheck.text import is_claim_like


class RuleBasedExtractor:
    name = "rule_based"
    version = "2"  # 2: markers after a full stop attach to the sentence before (M6)

    def extract(self, answer: str) -> ExtractionResult:
        claims = [
            Claim(
                id=f"c{i}",
                text=unit.text,
                source_span=unit.span,
                cited_source_ids=unit.cited_source_ids,
            )
            for i, unit in enumerate(u for u in sentence_units(answer) if is_claim_like(u.text))
        ]
        return ExtractionResult(claims=tuple(claims), extractor=self.name)
