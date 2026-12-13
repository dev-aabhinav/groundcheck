import pytest
from pydantic import ValidationError

from groundcheck.schemas import Claim, Label, Span, Verdict


def test_label_values_are_plain_strings() -> None:
    # The API and eval files store labels as these exact strings.
    assert Label.SUPPORTED.value == "supported"
    assert isinstance(Label.SUPPORTED, str)  # StrEnum members are real strings
    assert [label.value for label in Label] == ["supported", "contradicted", "not_enough_info"]


def test_span_slices_text() -> None:
    text = "Cheese slides off pizza. Add glue."
    assert Span(start=25, end=34).slice(text) == "Add glue."


def test_empty_span_is_allowed() -> None:
    assert Span(start=3, end=3).slice("abcdef") == ""


def test_span_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError):
        Span(start=5, end=2)


def test_span_rejects_negative_offsets() -> None:
    with pytest.raises(ValidationError):
        Span(start=-1, end=2)


def test_claim_is_immutable_and_hashable() -> None:
    claim = Claim(id="c1", text="Glue keeps cheese on pizza.", source_span=Span(start=0, end=27))
    with pytest.raises(ValidationError):
        claim.text = "changed"  # type: ignore[misc]
    assert claim in {claim}  # hashable, so usable as a cache key


def test_claim_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        Claim(id="c1", text="x", source_span=Span(start=0, end=1), typo_field=1)  # type: ignore[call-arg]


def test_claim_rejects_empty_text() -> None:
    with pytest.raises(ValidationError):
        Claim(id="c1", text="", source_span=Span(start=0, end=0))


@pytest.mark.parametrize("confidence", [-0.1, 1.1])
def test_verdict_confidence_must_be_a_probability(confidence: float) -> None:
    with pytest.raises(ValidationError):
        Verdict(claim_id="c1", label=Label.SUPPORTED, confidence=confidence, verifier="test")


def test_verdict_round_trips_through_json() -> None:
    verdict = Verdict(
        claim_id="c1",
        label=Label.CONTRADICTED,
        confidence=0.92,
        evidence_passage_id="s1-p3",
        evidence_quote="Glue is not food-safe.",
        verifier="nli",
    )
    assert Verdict.model_validate_json(verdict.model_dump_json()) == verdict
