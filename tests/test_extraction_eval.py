import json
from pathlib import Path
from typing import Any

import pytest

from groundcheck.claims.base import sentence_units
from groundcheck.evaluation.extraction import (
    AnswerScore,
    covers,
    score_extraction,
    stemmed_content_words,
)
from groundcheck.schemas import Claim, Span

GOLD = Path(__file__).resolve().parents[1] / "eval" / "extraction" / "gold.jsonl"

ANSWER = "Sure! The Blue Cafe opened in 1990 in Paris. It serves vegan pizza."
S1 = Span(start=6, end=44)  # "The Blue Cafe opened in 1990 in Paris."
S2 = Span(start=45, end=67)  # "It serves vegan pizza."
TOY_GOLD: dict[str, Any] = {
    "answer_id": "a",
    "sentences": [
        {"start": 0, "end": 5, "claims": []},
        {
            "start": S1.start,
            "end": S1.end,
            "claims": ["The Blue Cafe opened in 1990.", "The Blue Cafe opened in Paris."],
        },
        {"start": S2.start, "end": S2.end, "claims": ["The Blue Cafe serves vegan pizza."]},
    ],
}


def claim(i: int, text: str, span: Span) -> Claim:
    return Claim(id=f"c{i}", text=text, source_span=span)


def test_toy_spans_are_what_the_test_says() -> None:
    assert [u.span for u in sentence_units(ANSWER)][1:] == [S1, S2]


def test_light_stemming_matches_word_forms() -> None:
    assert stemmed_content_words("Sand the wall") == stemmed_content_words("walls sanded")


def test_cover_needs_same_sentence_and_enough_words() -> None:
    gold = "The Blue Cafe opened in 1990."
    assert covers(claim(0, "The Blue Cafe opened in 1990 in Paris.", S1), gold, S1)
    # Same words, wrong sentence: not a match.
    assert not covers(claim(0, "The Blue Cafe opened in 1990.", S2), gold, S1)
    # Shared subject words alone are not enough: 'paris' is what makes the
    # sibling claim different, and the 1990 claim does not mention it.
    sibling = "The Blue Cafe opened in Paris."
    assert not covers(claim(0, "The Blue Cafe opened in 1990.", S1), sibling, S1, [gold])
    assert covers(claim(0, "The Blue Cafe opened in 1990 in Paris.", S1), sibling, S1, [gold])
    # A pronoun loses the subject: 'blue' and 'cafe' are missing (3 of 5 found, below 0.75).
    assert not covers(
        claim(0, "It serves vegan pizza.", S2), "The Blue Cafe serves vegan pizza.", S2
    )


def test_atomic_self_contained_claims_score_perfectly() -> None:
    predicted = [
        claim(0, "The Blue Cafe opened in 1990.", S1),
        claim(1, "The Blue Cafe opened in Paris.", S1),
        claim(2, "The Blue Cafe serves vegan pizza.", S2),
    ]
    s = AnswerScore(TOY_GOLD, predicted)
    assert (s.n_gold, s.gold_covered, s.pred_matched, s.gold_per_matched_pred) == (3, 3, 3, 3)
    assert (s.cw_tp, s.cw_gold, s.cw_pred) == (2, 2, 2)


def test_whole_sentences_are_not_atomic_and_miss_pronoun_claims() -> None:
    predicted = [
        claim(0, "The Blue Cafe opened in 1990 in Paris.", S1),
        claim(1, "It serves vegan pizza.", S2),
    ]
    s = AnswerScore(TOY_GOLD, predicted)
    assert s.gold_covered == 2  # the pizza claim needs 'Blue Cafe'
    assert s.pred_matched == 1
    assert s.gold_per_matched_pred == 2  # one prediction holds two gold facts


def test_scores_have_intervals_and_counts() -> None:
    predicted = [claim(0, "The Blue Cafe opened in 1990 in Paris.", S1)]
    result = score_extraction([TOY_GOLD], [predicted], n_resamples=20)
    assert result["n_gold_claims"] == 3
    assert result["claim_recall"]["value"] == pytest.approx(2 / 3)
    assert result["claim_precision"]["value"] == 1.0
    assert result["checkworthy_recall"]["value"] == 0.5


def test_no_predictions_scores_zero_not_crash() -> None:
    result = score_extraction([TOY_GOLD], [[]], n_resamples=20)
    assert result["claim_recall"]["value"] == 0.0
    assert result["claim_precision"]["value"] == 0.0


# ---------- the committed gold file ----------


def gold_rows() -> list[dict[str, Any]]:
    return [json.loads(line) for line in GOLD.read_text().splitlines()]


def test_gold_sentences_are_our_sentence_units() -> None:
    for row in gold_rows():
        spans = [(s["start"], s["end"]) for s in row["sentences"]]
        assert spans == [(u.span.start, u.span.end) for u in sentence_units(row["answer"])]


def test_gold_has_six_answers_per_task_and_clean_claims() -> None:
    rows = gold_rows()
    assert len({r["answer_id"] for r in rows}) == len(rows) == 18
    for task in ("QA", "Summary", "Data2txt"):
        splits = sorted(r["split"] for r in rows if r["task"] == task)
        assert splits == ["dev"] * 2 + ["test"] * 4
    for r in rows:
        for s in r["sentences"]:
            for c in s["claims"]:
                assert c == c.strip() and c.endswith((".", '"')), c


def test_gold_claims_as_predictions_score_as_an_oracle() -> None:
    """The metric's ceiling. Atomicity is slightly above 1 because a few gold
    claims share most words with a sibling (documented in ADR 0023)."""
    gold = gold_rows()
    predictions = [
        [
            claim(i, text, Span(start=s["start"], end=s["end"]))
            for i, (s, text) in enumerate((s, t) for s in g["sentences"] for t in s["claims"])
        ]
        for g in gold
    ]
    result = score_extraction(gold, predictions, n_resamples=20)
    assert result["claim_recall"]["value"] == 1.0
    assert result["claim_precision"]["value"] == 1.0
    assert 1.0 <= result["gold_claims_per_matched_prediction"]["value"] < 1.02
