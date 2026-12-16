"""Citation check statuses, answer-level precision/recall, and the binary metrics."""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from groundcheck.citation_check import CitationStatus, check_citations, check_claim
from groundcheck.evaluation.citation import binary_scores, citation_metrics
from groundcheck.evaluation.datasets import attribution_bench
from groundcheck.evaluation.types import Prediction
from groundcheck.schemas import Claim, Label, Source, Span
from groundcheck.verifiers.base import VerifierResult


class KeywordVerifier:
    """Supported if the evidence contains the claim's last word; contradicted if
    it contains "not " + that word. Enough to drive every status by hand."""

    name, version = "keyword", "1"

    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def params(self) -> dict[str, object]:
        return {}

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        self.calls.append((claim, tuple(evidence)))
        word = claim.rstrip(".").split()[-1].lower()
        text = " ".join(evidence).lower()
        if f"not {word}" in text:
            return VerifierResult(label=Label.CONTRADICTED, confidence=0.9)
        if word in text:
            return VerifierResult(label=Label.SUPPORTED, confidence=0.9)
        return VerifierResult(label=Label.NOT_ENOUGH_INFO, confidence=0.9)


SOURCES = [
    Source(id="1", text="The cafe is in Paris."),
    Source(id="2", text="The cafe serves pizza."),
    Source(id="3", text="The cafe is not vegan."),
]


def claim(cid: str, text: str, cited: tuple[str, ...] = ()) -> Claim:
    return Claim(id=cid, text=text, source_span=Span(start=0, end=1), cited_source_ids=cited)


@pytest.mark.parametrize(
    ("text", "cited", "status"),
    [
        ("It is in Paris.", ("1",), CitationStatus.CORRECT),
        ("It serves pizza.", ("1",), CitationStatus.WRONG_SOURCE),
        ("It opened in 1990.", ("1",), CitationStatus.UNSUPPORTED),
        ("It serves pizza.", (), CitationStatus.UNCITED_SUPPORTED),
        ("It opened in 1990.", (), CitationStatus.UNCITED_UNSUPPORTED),
        ("It serves pizza.", ("9",), CitationStatus.WRONG_SOURCE),  # [9] points nowhere
    ],
)
def test_each_status(text: str, cited: tuple[str, ...], status: CitationStatus) -> None:
    assert check_claim(claim("c", text, cited), SOURCES, KeywordVerifier()).status is status


def test_every_source_is_read_on_its_own() -> None:
    verifier = KeywordVerifier()
    result = check_claim(claim("c", "It is in Paris.", ("2", "2")), SOURCES, verifier)
    assert [v.source_id for v in result.verdicts] == ["2", "1", "3"]  # cited first, once
    assert [len(e) for _c, e in verifier.calls] == [1, 1, 1]
    assert result.supporting_source_ids == ("1",)


def test_contradicting_citation_is_reported() -> None:
    result = check_claim(claim("c", "The cafe is vegan.", ("3",)), SOURCES, KeywordVerifier())
    assert result.status is CitationStatus.UNSUPPORTED
    assert result.contradicting_cited_ids == ("3",)


def test_answer_level_precision_and_recall() -> None:
    claims = [
        claim("a", "It is in Paris.", ("1", "2")),  # 1 of 2 citations supports
        claim("b", "It serves pizza.", ("1",)),  # wrong source
        claim("c", "It serves pizza."),  # supported, uncited
        claim("d", "It opened in 1990."),  # nothing supports
    ]
    report = check_citations(claims, SOURCES, KeywordVerifier())
    assert (report.n_citations, report.n_supporting_citations) == (3, 1)
    assert report.citation_precision == pytest.approx(1 / 3)
    # a, b, c are supported by some source; only a has a supporting citation.
    assert report.citation_recall == pytest.approx(1 / 3)


def test_no_citations_means_undefined_precision() -> None:
    report = check_citations([claim("a", "It opened in 1990.")], SOURCES, KeywordVerifier())
    assert report.citation_precision is None and report.citation_recall is None


# ---------- metrics ----------


def test_binary_scores_by_hand() -> None:
    gold = np.array([True, True, False, False])
    pred = np.array([True, False, True, False])
    s = binary_scores(gold, pred)
    assert s["support_precision"] == 0.5 and s["support_recall"] == 0.5
    assert s["flag_precision"] == 0.5 and s["flag_recall"] == 0.5
    assert s["macro_f1"] == 0.5 and s["accuracy"] == 0.5
    assert s["estimated_citation_precision"] == 0.5 and s["human_citation_precision"] == 0.5


def test_citation_metrics_collapse_contradicted_to_not_supported() -> None:
    def p(i: int, gold: Label, pred: Label) -> Prediction:
        return Prediction(
            id=str(i),
            gold=gold,
            pred=pred,
            confidence=1.0,
            latency_ms=1.0,
            group=str(i),
            subset="x",
        )

    preds = [
        p(0, Label.SUPPORTED, Label.SUPPORTED),
        p(1, Label.NOT_ENOUGH_INFO, Label.CONTRADICTED),
        p(2, Label.NOT_ENOUGH_INFO, Label.NOT_ENOUGH_INFO),
    ]
    metrics = citation_metrics(preds, n_resamples=50)
    assert metrics["macro_f1"]["value"] == 1.0
    assert metrics["by_subset"]["x"]["n_examples"] == 3


def test_attribution_bench_rows_map_to_our_labels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [
        '{"id": "a", "question": "q", "claim": "C1", "references": ["Ev", " "], '
        '"attribution_label": "attributable", "src_dataset": "ExpertQA"}',
        '{"id": "b", "question": "q", "claim": "C2", "references": ["Ev"], '
        '"attribution_label": "not attributable", "src_dataset": "ExpertQA"}',
    ]
    path = tmp_path / "dev.jsonl"
    path.write_text("\n".join(rows))
    monkeypatch.setattr(attribution_bench, "raw_path", lambda key, raw_dir: path)
    a, b = attribution_bench.load("dev", tmp_path)
    assert (a.label, b.label) == (Label.SUPPORTED, Label.NOT_ENOUGH_INFO)
    assert a.evidence == ("Ev",)  # blank references dropped
    assert a.group == b.group == "ExpertQA::q" and a.subset == "ExpertQA"
    with pytest.raises(ValueError):
        attribution_bench.raw_key("train")
