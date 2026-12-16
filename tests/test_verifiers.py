"""NLI verifier, evidence selection, LLM judge and cascade, with fake models.

Fakes return hand-chosen probabilities, so every expected verdict can be
worked out by hand and no model is downloaded.
"""

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from groundcheck.llm.base import LLMError, LLMResponse
from groundcheck.llm.budget import BudgetedClient, BudgetExceeded
from groundcheck.retrieval.bm25 import BM25Ranker
from groundcheck.retrieval.models import MODELS, NLI_LABELS, FloatArray, ModelSpec, softmax
from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult
from groundcheck.verifiers.cascade import CascadeVerifier
from groundcheck.verifiers.evidence import EvidenceSelector, Selected
from groundcheck.verifiers.llm_judge import OUTPUT_SCHEMA, LLMJudgeVerifier, format_prompt
from groundcheck.verifiers.nli import NLIScores, NLIVerifier, decide

REPO = Path(__file__).resolve().parents[1]

# Rows in the model's own label order: contradiction, entailment, neutral.
ENTAILS = [0.05, 0.90, 0.05]
CONTRADICTS = [0.80, 0.05, 0.15]
NEUTRAL = [0.10, 0.10, 0.80]


class FakeNLI:
    """Looks up each premise's row by a keyword; unknown premises are neutral."""

    name = "fake-nli"
    spec = ModelSpec("fake/nli", "0" * 40, "MIT", max_length=8, pooling="none", labels=NLI_LABELS)

    def __init__(self, rows: dict[str, list[float]]) -> None:
        self.rows = rows
        self.pairs: list[tuple[str, str]] = []

    def probabilities(self, pairs: Sequence[tuple[str, str]]) -> FloatArray:
        self.pairs.extend(pairs)
        out = []
        for premise, _claim in pairs:
            row = next((r for key, r in self.rows.items() if key in premise), NEUTRAL)
            out.append(row)
        return np.array(out, dtype=np.float32)


def selector(top_k: int = 5) -> EvidenceSelector:
    return EvidenceSelector(BM25Ranker(), top_k=top_k)


# ---------- evidence selection ----------


def test_short_evidence_is_kept_whole_and_in_order() -> None:
    chosen = selector().select("cafe", ["The cafe opened in 1990. It is in Paris.", "Owner: Ana."])
    assert [s.text for s in chosen] == [
        "The cafe opened in 1990.",
        "It is in Paris.",
        "Owner: Ana.",
    ]
    assert [s.evidence_index for s in chosen] == [0, 0, 1]
    assert [s.rank for s in chosen] == [0, 1, 2]


def test_long_evidence_keeps_top_k_by_retrieval_in_document_order() -> None:
    text = " ".join(f"Filler sentence number {i}." for i in range(10))
    evidence = [text + " The cafe opened in 1990.", "Ana Ruiz owns the cafe."]
    chosen = selector(top_k=2).select("When did the cafe open?", evidence)
    assert len(chosen) == 2
    assert {s.text for s in chosen} == {"The cafe opened in 1990.", "Ana Ruiz owns the cafe."}
    assert [s.evidence_index for s in chosen] == [0, 1]  # document order, not rank order


def test_no_evidence_selects_nothing() -> None:
    assert selector().select("claim", []) == []


def test_skip_wordless_drops_punctuation_passages_but_keeps_positions() -> None:
    # What the sentence splitter makes of a JSON source, one string per piece.
    fragments = ["{", '"name": "Cafe Ana",', "},", '"WiFi": "free",', "}"]
    skip = EvidenceSelector(BM25Ranker(), top_k=2, skip_wordless=True)
    assert skip.params()["skip_wordless"] is True
    chosen = skip.select("The cafe has free WiFi.", fragments)
    assert [s.text for s in chosen] == ['"name": "Cafe Ana",', '"WiFi": "free",']
    assert [s.position for s in chosen] == [1, 3]  # positions in the full list
    # Without the option, punctuation competes for the two slots.
    assert len(EvidenceSelector(BM25Ranker(), top_k=2).select("claim", fragments)) == 2


def test_skip_wordless_keeps_everything_when_nothing_has_words() -> None:
    skip = EvidenceSelector(BM25Ranker(), skip_wordless=True)
    assert [s.text for s in skip.select("claim", ["{", "}"])] == ["{", "}"]


# ---------- NLI decision rule ----------


def scores(e: float, c: float) -> NLIScores:
    passage = Selected(evidence_index=2, position=0, rank=0, text="The quote.")
    return NLIScores(e, c, 0, 0, (passage,))


def test_decide_thresholds_and_tie_break() -> None:
    assert decide(scores(0.9, 0.0), 0.5, 0.5, "n").label is Label.SUPPORTED
    assert decide(scores(0.1, 0.7), 0.5, 0.5, "n").label is Label.CONTRADICTED
    # Both pass: the larger probability wins.
    assert decide(scores(0.6, 0.8), 0.5, 0.5, "n").label is Label.CONTRADICTED
    result = decide(scores(0.4, 0.3), 0.5, 0.5, "n")
    assert result.label is Label.NOT_ENOUGH_INFO
    assert result.confidence == pytest.approx(0.6)  # 1 - the stronger signal
    assert result.quote is None


def test_decide_points_at_the_passage() -> None:
    result = decide(scores(0.9, 0.0), 0.5, 0.5, "n")
    assert (result.evidence_index, result.quote, result.decided_by) == (2, "The quote.", "n")


def test_concat_mode_asks_once_with_the_joined_premise() -> None:
    model = FakeNLI({"1990": ENTAILS})
    verifier = NLIVerifier("nli-test", model, selector(), mode="concat")
    result = verifier.verify("The cafe opened in 1990.", ["It is in Paris. It opened in 1990."])
    assert model.pairs == [("It is in Paris. It opened in 1990.", "The cafe opened in 1990.")]
    assert result.label is Label.SUPPORTED
    assert result.confidence == pytest.approx(0.9)
    assert result.quote == "It is in Paris."  # the top-ranked passage, by design


def test_max_mode_scores_each_passage_and_quotes_the_strongest() -> None:
    model = FakeNLI({"1990": ENTAILS, "1985": CONTRADICTS})
    verifier = NLIVerifier("nli-test", model, selector(), mode="max", contradict_threshold=0.7)
    result = verifier.verify("The cafe opened in 1990.", ["Paris.", "It opened in 1985."])
    assert len(model.pairs) == 2
    # Entailment 0.05 < 0.5 everywhere; contradiction 0.8 >= 0.7 in passage 2.
    assert result.label is Label.CONTRADICTED
    assert (result.evidence_index, result.quote) == (1, "It opened in 1985.")


def test_hybrid_mode_takes_the_best_single_passage_when_joining_hides_it() -> None:
    # The joined premise contains "Paris" (listed first in the fake), so it reads
    # as neutral; the single passage "It opened in 1990." entails.
    model = FakeNLI({"Paris. It": NEUTRAL, "1990": ENTAILS, "1985": CONTRADICTS})
    verifier = NLIVerifier("nli-test", model, selector(), mode="hybrid")
    result = verifier.verify("The cafe opened in 1990.", ["Paris.", "It opened in 1990."])
    assert len(model.pairs) == 3  # joined premise, then the two passages
    assert model.pairs[0][0] == "Paris. It opened in 1990."
    assert result.label is Label.SUPPORTED
    assert (result.evidence_index, result.quote) == (1, "It opened in 1990.")


def test_hybrid_mode_ignores_single_passage_contradictions() -> None:
    # A single passage contradicts strongly, but the joined premise does not:
    # contradiction comes from the joined premise only.
    model = FakeNLI({"Paris. It": NEUTRAL, "1985": CONTRADICTS})
    verifier = NLIVerifier("nli-test", model, selector(), mode="hybrid", contradict_threshold=0.5)
    result = verifier.verify("The cafe opened in 1990.", ["Paris.", "It opened in 1985."])
    assert result.label is Label.NOT_ENOUGH_INFO


def test_no_evidence_is_not_enough_info_without_a_model_call() -> None:
    model = FakeNLI({})
    result = NLIVerifier("nli-test", model, selector()).verify("claim", [])
    assert result.label is Label.NOT_ENOUGH_INFO and model.pairs == []


def test_nli_rejects_bad_settings() -> None:
    with pytest.raises(ValueError):
        NLIVerifier("x", FakeNLI({}), selector(), mode="mean")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        NLIVerifier("x", FakeNLI({}), selector(), support_threshold=0.0)


def test_softmax_rows_sum_to_one_even_for_large_logits() -> None:
    probs = softmax(np.array([[1000.0, 0.0, -1000.0], [1.0, 1.0, 1.0]], dtype=np.float32))
    assert np.allclose(probs.sum(axis=1), 1.0)
    assert probs[0, 0] == pytest.approx(1.0) and probs[1, 0] == pytest.approx(1 / 3)


def test_nli_models_are_pinned_and_labelled() -> None:
    names = [n for n in MODELS if n.startswith("nli-")]
    assert len(names) == 6  # three sizes, fp32 and int8
    for name in names:
        assert MODELS[name].labels == ("contradiction", "entailment", "neutral")
    assert MODELS["nli-deberta-v3-base-int8"].onnx_file == "onnx/model_quint8_avx2.onnx"


# ---------- LLM judge ----------


class FakeLLM:
    model = "fake"

    def __init__(self, data: dict[str, Any] | None = None, error: LLMError | None = None) -> None:
        self.data, self.error = data, error
        self.calls: list[str] = []

    def complete_json(
        self, *, system: str, user: str, schema: dict[str, Any], max_tokens: int
    ) -> LLMResponse:
        self.calls.append(user)
        if self.error:
            raise self.error
        assert self.data is not None
        return LLMResponse(
            data=self.data, model="fake", input_tokens=200, output_tokens=40, cost_usd=0.001
        )


EVIDENCE = ["The cafe opened in 1985. It is in Paris."]


def judge(data: dict[str, Any] | None = None, error: LLMError | None = None) -> LLMJudgeVerifier:
    return LLMJudgeVerifier(FakeLLM(data, error), selector())


def test_judge_uses_our_passage_text_and_its_reason() -> None:
    verifier = judge(
        {"label": "contradicted", "passage": 0, "confidence": "high", "reason": "Says  1985."}
    )
    result = verifier.verify("The cafe opened in 1990.", EVIDENCE)
    assert result.label is Label.CONTRADICTED
    assert (result.quote, result.evidence_index) == ("The cafe opened in 1985.", 0)
    assert (result.confidence, result.cost_usd, result.rationale) == (0.9, 0.001, "Says 1985.")
    assert verifier.client.calls == [  # type: ignore[attr-defined]
        "Claim: The cafe opened in 1990.\n\nPassages:\n[0] The cafe opened in 1985.\n"
        "[1] It is in Paris."
    ]


def test_judge_out_of_range_passage_keeps_label_drops_quote() -> None:
    data = {"label": "supported", "passage": 7, "confidence": "low", "reason": "ok"}
    result = judge(data).verify("claim", EVIDENCE)
    assert result.label is Label.SUPPORTED and result.quote is None and result.confidence == 0.5


def test_judge_failures_are_marked_and_still_billed() -> None:
    failed = judge(error=LLMError("timeout", cost_usd=0.0005)).verify("claim", EVIDENCE)
    assert failed.fallback_reason == "llm error: timeout"
    assert (failed.label, failed.confidence, failed.cost_usd) == (
        Label.NOT_ENOUGH_INFO,
        0.0,
        0.0005,
    )
    invalid = judge({"label": "maybe", "passage": 0, "confidence": "high", "reason": ""})
    assert invalid.verify("claim", EVIDENCE).fallback_reason == "invalid output: 1 errors"


def test_judge_schema_lists_our_labels() -> None:
    assert OUTPUT_SCHEMA["properties"]["label"]["enum"] == [
        "supported",
        "contradicted",
        "not_enough_info",
    ]
    assert format_prompt("c", []) == "Claim: c\n\nPassages:\n"


def test_judge_with_no_evidence_does_not_call() -> None:
    verifier = judge({})
    assert verifier.verify("claim", []).label is Label.NOT_ENOUGH_INFO
    assert verifier.client.calls == []  # type: ignore[attr-defined]


# ---------- cascade and budget ----------


class Fixed:
    def __init__(self, name: str, result: VerifierResult) -> None:
        self.name, self.version, self.result, self.calls = name, "1", result, 0

    def params(self) -> dict[str, object]:
        return {}

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        self.calls += 1
        return self.result


def test_cascade_escalates_only_uncertain_claims() -> None:
    sure = Fixed("nli", VerifierResult(label=Label.SUPPORTED, confidence=0.95))
    editor = Fixed("llm", VerifierResult(label=Label.CONTRADICTED, confidence=0.9, cost_usd=0.01))
    assert CascadeVerifier(sure, editor, 0.8).verify("c", ["e"]).label is Label.SUPPORTED
    assert editor.calls == 0
    unsure = Fixed("nli", VerifierResult(label=Label.SUPPORTED, confidence=0.6))
    result = CascadeVerifier(unsure, editor, 0.8).verify("c", ["e"])
    assert (result.label, result.cost_usd, editor.calls) == (Label.CONTRADICTED, 0.01, 1)


def test_cascade_keeps_first_verdict_when_second_fails() -> None:
    unsure = Fixed("nli", VerifierResult(label=Label.SUPPORTED, confidence=0.6))
    broken = Fixed(
        "llm",
        VerifierResult(
            label=Label.NOT_ENOUGH_INFO, confidence=0.0, cost_usd=0.002, fallback_reason="x"
        ),
    )
    result = CascadeVerifier(unsure, broken, 0.8).verify("c", ["e"])
    assert (result.label, result.cost_usd, result.fallback_reason) == (Label.SUPPORTED, 0.002, "x")


def test_budget_refuses_calls_once_spent() -> None:
    data = {"label": "supported", "passage": 0, "confidence": "high", "reason": "r"}
    client = BudgetedClient(FakeLLM(data), max_cost_usd=0.0015)
    verifier = LLMJudgeVerifier(client, selector())
    assert verifier.verify("c", EVIDENCE).fallback_reason is None  # spent 0.001
    assert verifier.verify("c", EVIDENCE).fallback_reason is None  # 0.001 < cap: allowed, 0.002
    third = verifier.verify("c", EVIDENCE)
    assert third.fallback_reason is not None and "budget" in third.fallback_reason
    assert client.exhausted and client.spent == pytest.approx(0.002)
    assert issubclass(BudgetExceeded, LLMError)


def test_budget_counts_failed_calls() -> None:
    client = BudgetedClient(FakeLLM(error=LLMError("bad json", cost_usd=0.003)), max_cost_usd=1.0)
    with pytest.raises(LLMError):
        client.complete_json(system="s", user="u", schema={}, max_tokens=1)
    assert client.spent == pytest.approx(0.003)


# ---------- real models (opt-in) ----------


@pytest.mark.skipif(
    os.environ.get("GROUNDCHECK_TEST_MODELS") != "1",
    reason="downloads models; set GROUNDCHECK_TEST_MODELS=1",
)
def test_real_nli_models_match_the_model_card_example() -> None:
    from groundcheck.retrieval.models import NLIModel

    # The model card's example pairs and the labels it documents.
    pairs = [
        ("A man is eating pizza", "A man eats something"),
        (
            "A black race car starts up in front of a crowd of people.",
            "A man is driving down a lonely road.",
        ),
    ]
    for size in ("xsmall", "small", "base"):
        for suffix in ("", "-int8"):
            model = NLIModel(f"nli-deberta-v3-{size}{suffix}", REPO / "models")
            probs = model.probabilities(pairs)
            assert [NLI_LABELS[i] for i in probs.argmax(axis=1)] == ["entailment", "contradiction"]
