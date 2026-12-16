"""Claim extraction tests. The LLM is always a fake: no network, no cost."""

from typing import Any

import pytest
from pydantic import SecretStr

from groundcheck.claims.base import sentence_units
from groundcheck.claims.citations import find_citations, is_citation_only, strip_citations
from groundcheck.claims.factory import make_extractor
from groundcheck.claims.llm_extractor import OUTPUT_SCHEMA, LLMClaimExtractor, format_sentences
from groundcheck.claims.rule_based import RuleBasedExtractor
from groundcheck.config import Settings
from groundcheck.llm.base import LLMError, LLMResponse

ANSWER = "Hi! The Blue Cafe opened in 1990 in Paris [1]. It serves vegan pizza. [2][3]"


# ---------- citations ----------


def test_find_citations_in_order_without_duplicates() -> None:
    assert find_citations("A [2] b [1, 2] c [10].") == ("2", "1", "10")
    assert find_citations("No markers [sic] here.") == ()


def test_strip_citations_tidies_spacing() -> None:
    assert strip_citations("Glue is safe [1].") == "Glue is safe."
    assert strip_citations("A [1] , B") == "A, B"


def test_is_citation_only() -> None:
    assert is_citation_only("[2][3]")
    assert is_citation_only("[1].")
    assert not is_citation_only("Glue [1]")
    assert not is_citation_only("")


# ---------- sentence units ----------


def test_trailing_citation_markers_merge_into_previous_sentence() -> None:
    units = sentence_units(ANSWER)
    assert [u.text for u in units] == [
        "Hi!",
        "The Blue Cafe opened in 1990 in Paris.",
        "It serves vegan pizza.",
    ]
    assert units[1].cited_source_ids == ("1",)
    assert units[2].cited_source_ids == ("2", "3")
    # The merged span now runs to the end of the markers.
    assert units[2].span.slice(ANSWER) == "It serves vegan pizza. [2][3]"


# ---------- rule-based ----------


def test_rule_based_keeps_claim_like_sentences_with_spans_and_citations() -> None:
    result = RuleBasedExtractor().extract(ANSWER)
    assert result.extractor == "rule_based" and result.cost_usd == 0.0
    assert [c.text for c in result.claims] == [
        "The Blue Cafe opened in 1990 in Paris.",
        "It serves vegan pizza.",
    ]
    assert [c.id for c in result.claims] == ["c0", "c1"]
    assert result.claims[0].source_span.slice(ANSWER).startswith("The Blue Cafe")
    assert result.claims[1].cited_source_ids == ("2", "3")


def test_rule_based_on_empty_answer() -> None:
    assert RuleBasedExtractor().extract("   ").claims == ()


# ---------- LLM extractor ----------


class FakeLLM:
    model = "fake"

    def __init__(self, data: dict[str, Any] | None = None, error: LLMError | None = None) -> None:
        self.data, self.error = data, error
        self.calls: list[dict[str, Any]] = []

    def complete_json(
        self, *, system: str, user: str, schema: dict[str, Any], max_tokens: int
    ) -> LLMResponse:
        self.calls.append({"system": system, "user": user, "schema": schema})
        if self.error:
            raise self.error
        assert self.data is not None
        return LLMResponse(
            data=self.data, model="fake", input_tokens=100, output_tokens=50, cost_usd=0.002
        )


def test_llm_claims_use_our_sentence_spans_and_citations() -> None:
    llm = FakeLLM(
        {
            "claims": [
                {"sentence": 1, "claim": "The Blue Cafe opened in 1990."},
                {"sentence": 1, "claim": "The Blue Cafe opened in  Paris."},
                {"sentence": 2, "claim": "The Blue Cafe serves vegan pizza."},
            ]
        }
    )
    result = LLMClaimExtractor(llm).extract(ANSWER)
    assert result.extractor == "llm" and result.fallback_reason is None
    assert result.cost_usd == pytest.approx(0.002)
    assert [c.text for c in result.claims][1] == "The Blue Cafe opened in Paris."  # spaces tidied
    units = sentence_units(ANSWER)
    assert result.claims[0].source_span == units[1].span
    assert result.claims[2].cited_source_ids == ("2", "3")
    # The model saw numbered sentences without citation markers.
    assert llm.calls[0]["user"] == format_sentences([u.text for u in units])
    assert llm.calls[0]["user"].split("\n")[1] == "[1] The Blue Cafe opened in 1990 in Paris."
    assert llm.calls[0]["schema"] == OUTPUT_SCHEMA


def test_llm_items_with_impossible_sentence_numbers_are_dropped() -> None:
    llm = FakeLLM(
        {
            "claims": [
                {"sentence": 7, "claim": "x"},
                {"sentence": -1, "claim": "y"},
                {"sentence": 1, "claim": "   "},
                {"sentence": 2, "claim": "ok"},
            ]
        }
    )
    result = LLMClaimExtractor(llm).extract(ANSWER)
    assert [c.text for c in result.claims] == ["ok"]
    assert result.invalid_items == 3


def test_llm_error_falls_back_to_rules_and_keeps_the_cost() -> None:
    result = LLMClaimExtractor(FakeLLM(error=LLMError("refused", cost_usd=0.001))).extract(ANSWER)
    assert result.extractor == "rule_based"
    assert result.fallback_reason is not None and "refused" in result.fallback_reason
    assert result.cost_usd == pytest.approx(0.001)
    assert len(result.claims) == 2


def test_malformed_llm_output_falls_back() -> None:
    result = LLMClaimExtractor(FakeLLM({"claims": [{"sentence": "one"}]})).extract(ANSWER)
    assert result.extractor == "rule_based"
    assert result.fallback_reason is not None and "invalid output" in result.fallback_reason


def test_llm_not_called_for_empty_answer() -> None:
    llm = FakeLLM({"claims": []})
    assert LLMClaimExtractor(llm).extract("").claims == ()
    assert llm.calls == []


# ---------- factory ----------


def test_factory_defaults_to_free_rule_based_extractor() -> None:
    assert isinstance(make_extractor(Settings(_env_file=None)), RuleBasedExtractor)
    with_key_but_demo = Settings(_env_file=None, llm_api_key=SecretStr("k"))
    assert isinstance(make_extractor(with_key_but_demo), RuleBasedExtractor)


def test_factory_uses_llm_with_key_and_demo_off() -> None:
    settings = Settings(_env_file=None, llm_api_key=SecretStr("k"), demo_mode=False)
    assert isinstance(make_extractor(settings), LLMClaimExtractor)


def test_marker_after_full_stop_mid_paragraph_belongs_to_the_sentence_before() -> None:
    # Found in M6: "Paris. [1] The cafe..." used to give [1] to the *next* sentence.
    answer = "The cafe is in Paris. [1] It serves pizza. [2, 3] It opened in 1990."
    units = sentence_units(answer)
    assert [(u.text, u.cited_source_ids) for u in units] == [
        ("The cafe is in Paris.", ("1",)),
        ("It serves pizza.", ("2", "3")),
        ("It opened in 1990.", ()),
    ]
    assert [u.span.slice(answer) for u in units] == [
        "The cafe is in Paris. [1]",
        "It serves pizza. [2, 3]",
        "It opened in 1990.",
    ]
