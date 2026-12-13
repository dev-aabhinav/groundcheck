import pytest

from groundcheck.schemas import Label
from groundcheck.text import content_words
from groundcheck.verifiers.base import Verifier
from groundcheck.verifiers.word_overlap import WordOverlapVerifier


def test_stopwords_are_ignored() -> None:
    assert content_words("The glue is in the pizza") == {"glue", "pizza"}


def test_high_overlap_is_supported_with_best_evidence() -> None:
    verifier = WordOverlapVerifier(threshold=0.5)
    evidence = ["Pizza ovens are hot.", "Glue is not safe to eat on pizza."]
    result = verifier.verify("Glue is not safe on pizza.", evidence)
    assert result.label is Label.SUPPORTED
    assert result.evidence_index == 1
    assert result.quote == evidence[1]
    assert result.confidence == pytest.approx(1.0)


def test_low_overlap_is_not_enough_info() -> None:
    result = WordOverlapVerifier(threshold=0.5).verify("Mars has two moons.", ["Pizza is tasty."])
    assert result.label is Label.NOT_ENOUGH_INFO
    assert result.confidence == pytest.approx(1.0)
    assert result.quote is None


def test_baseline_cannot_see_contradictions() -> None:
    # Same content words, opposite meaning: word counting calls it supported.
    result = WordOverlapVerifier().verify("Paris is in France.", ["Paris is not in France."])
    assert result.label is Label.SUPPORTED


def test_claim_with_only_stopwords_or_no_evidence() -> None:
    verifier = WordOverlapVerifier()
    assert verifier.verify("It is.", ["It is."]).label is Label.NOT_ENOUGH_INFO
    assert verifier.verify("Mars has moons.", []).label is Label.NOT_ENOUGH_INFO


def test_threshold_must_be_a_fraction() -> None:
    with pytest.raises(ValueError):
        WordOverlapVerifier(threshold=1.5)


def test_satisfies_the_verifier_protocol() -> None:
    verifier: Verifier = WordOverlapVerifier(threshold=0.3)  # mypy checks this line
    assert verifier.params() == {"threshold": 0.3}


def test_majority_baseline_always_says_supported() -> None:
    from groundcheck.verifiers.majority import MajorityVerifier

    verifier: Verifier = MajorityVerifier()
    result = verifier.verify("Anything at all.", [])
    assert result.label is Label.SUPPORTED and result.confidence == 1.0
