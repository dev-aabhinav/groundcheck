"""Score a claim extractor against hand-written gold claims.

Newsroom picture: the gold file is a senior editor's own red-pen underlines on
18 drafts. We lay the extractor's underlines over them and ask four things:
did it underline everything the editor did (recall), is everything it
underlined something the editor also cared about (precision), does each
underline hold one fact or several (atomicity), and did it pick the right
sentences at all (check-worthiness)?

Matching rule (ADR 0023). A predicted claim *covers* a gold claim when
  1. their source spans overlap (same sentence),
  2. at least MATCH_THRESHOLD of the gold claim's content words, after light
     stemming, appear in the predicted claim, and
  3. at least DISTINCT_THRESHOLD of the gold claim's *distinctive* words
     appear too. Distinctive words are those no other gold claim of the same
     sentence uses: for "The cafe opened in 1990" next to "The cafe opened
     in Paris" they are {1990} and {paris}. Without this rule the shared
     subject words alone would let "opened in 1990" cover "opened in Paris",
     and atomicity could not be measured.
Word overlap is crude, but cheap, deterministic and explainable. A whole
sentence covers every gold claim it states explicitly (so its atomicity
score shows how many facts it bundles). A sentence whose subject is a
pronoun ("It serves pizza") misses the subject words and usually fails
rule 2: exactly the self-containedness we want to measure.
"""

from collections.abc import Sequence
from typing import Any

from groundcheck.evaluation.bootstrap import IndexArray, Interval, bootstrap
from groundcheck.schemas import Claim, Span
from groundcheck.text import content_words

MATCH_THRESHOLD = 0.75
DISTINCT_THRESHOLD = 0.5
_SUFFIXES = ("ing", "ed", "es", "s")


def _stem(word: str) -> str:
    """Strip one common English suffix, so 'sanded' meets 'sand' and 'tacos'
    meets 'taco'. Deliberately tiny: a real stemmer would be one more
    dependency for little gain at this size."""
    for suffix in _SUFFIXES:
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def stemmed_content_words(text: str) -> set[str]:
    return {_stem(w) for w in content_words(text)}


def _overlaps(a: Span, b: Span) -> bool:
    return a.start < b.end and b.start < a.end


def covers(predicted: Claim, gold_text: str, gold_span: Span, siblings: Sequence[str] = ()) -> bool:
    """True if `predicted` states the gold claim (rules in the module docstring).

    `siblings` are the other gold claims of the same sentence.
    """
    if not _overlaps(predicted.source_span, gold_span):
        return False
    gold_words = stemmed_content_words(gold_text)
    if not gold_words:
        return False
    found = gold_words & stemmed_content_words(predicted.text)
    if len(found) / len(gold_words) < MATCH_THRESHOLD:
        return False
    shared: set[str] = set().union(*(stemmed_content_words(s) for s in siblings))
    distinctive = gold_words - shared
    return not distinctive or len(distinctive & found) / len(distinctive) >= DISTINCT_THRESHOLD


class AnswerScore:
    """Counts for one answer; metrics are ratios of counts summed over answers,
    so long answers weigh more, as they do in real use."""

    def __init__(self, gold: dict[str, Any], predicted: Sequence[Claim]) -> None:
        sentences = gold["sentences"]
        gold_claims = [
            (text, Span(start=s["start"], end=s["end"]), [o for o in s["claims"] if o != text])
            for s in sentences
            for text in s["claims"]
        ]
        # matrix[p][g]: does predicted claim p cover gold claim g?
        matrix = [[covers(p, *g) for g in gold_claims] for p in predicted]
        self.n_gold = len(gold_claims)
        self.n_pred = len(predicted)
        self.gold_covered = sum(any(row[g] for row in matrix) for g in range(self.n_gold))
        covering = [sum(row) for row in matrix if any(row)]
        self.pred_matched = len(covering)
        self.gold_per_matched_pred = sum(covering)
        # Check-worthiness, per sentence: gold says yes if it has gold claims;
        # the extractor says yes if any of its claims comes from that sentence.
        gold_cw = [bool(s["claims"]) for s in sentences]
        pred_cw = [
            any(
                p.source_span.start < s["end"] and s["start"] < p.source_span.end for p in predicted
            )
            for s in sentences
        ]
        self.cw_tp = sum(g and p for g, p in zip(gold_cw, pred_cw, strict=True))
        self.cw_gold = sum(gold_cw)
        self.cw_pred = sum(pred_cw)


def _ratio(num: float, den: float) -> float:
    return num / den if den else 0.0


def _metrics(scores: Sequence[AnswerScore], idx: IndexArray) -> dict[str, float]:
    part = [scores[i] for i in idx]

    def total(attr: str) -> float:
        return float(sum(getattr(s, attr) for s in part))

    return {
        "claim_recall": _ratio(total("gold_covered"), total("n_gold")),
        "claim_precision": _ratio(total("pred_matched"), total("n_pred")),
        "gold_claims_per_matched_prediction": _ratio(
            total("gold_per_matched_pred"), total("pred_matched")
        ),
        "checkworthy_precision": _ratio(total("cw_tp"), total("cw_pred")),
        "checkworthy_recall": _ratio(total("cw_tp"), total("cw_gold")),
    }


def score_extraction(
    gold: Sequence[dict[str, Any]],
    predictions: Sequence[Sequence[Claim]],
    *,
    n_resamples: int = 1000,
) -> dict[str, Any]:
    """Point estimates with 95% intervals from a bootstrap over answers.

    Answers, not claims, are resampled: claims of one answer share a writer,
    a topic and an extractor call, so they are not independent.
    """
    scores = [AnswerScore(g, p) for g, p in zip(gold, predictions, strict=True)]
    intervals: dict[str, Interval] = bootstrap(
        lambda idx: _metrics(scores, idx),
        [g["answer_id"] for g in gold],
        n_resamples=n_resamples,
    )
    return {
        "n_answers": len(scores),
        "n_gold_claims": sum(s.n_gold for s in scores),
        "n_predicted_claims": sum(s.n_pred for s in scores),
        "match_threshold": MATCH_THRESHOLD,
        **{
            name: {"value": i.value, "ci_low": i.low, "ci_high": i.high}
            for name, i in intervals.items()
        },
    }
