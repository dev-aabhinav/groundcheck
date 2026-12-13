import numpy as np
import pytest
from sklearn.metrics import (  # type: ignore[import-untyped]  # no type stubs
    f1_score,
    precision_recall_fscore_support,
)

from groundcheck.evaluation import metrics as m
from groundcheck.schemas import Label

S, C, N = Label.SUPPORTED, Label.CONTRADICTED, Label.NOT_ENOUGH_INFO


def test_confusion_matrix_by_hand() -> None:
    gold = m.encode([S, S, C, N, N])
    pred = m.encode([S, C, C, S, N])
    assert m.confusion_matrix(gold, pred).tolist() == [
        [1, 1, 0],  # gold supported: 1 right, 1 called contradicted
        [0, 1, 0],
        [1, 0, 1],
    ]


def test_per_class_by_hand() -> None:
    gold = m.encode([S, S, C, N, N])
    pred = m.encode([S, C, C, S, N])
    scores = m.per_class(m.confusion_matrix(gold, pred))
    # supported: predicted twice (1 right) -> P = 1/2; gold twice (1 found) -> R = 1/2
    assert scores["precision"].tolist() == pytest.approx([0.5, 0.5, 1.0])
    assert scores["recall"].tolist() == pytest.approx([0.5, 1.0, 0.5])
    assert scores["f1"].tolist() == pytest.approx([0.5, 2 / 3, 2 / 3])
    assert m.accuracy(gold, pred) == pytest.approx(0.6)


def test_matches_scikit_learn_on_random_data() -> None:
    rng = np.random.default_rng(0)
    gold = rng.integers(0, 3, size=500)
    pred = rng.integers(0, 3, size=500)
    ours = m.per_class(m.confusion_matrix(gold, pred))
    p, r, f, support = precision_recall_fscore_support(
        gold, pred, labels=[0, 1, 2], average=None, zero_division=0
    )
    assert np.allclose(ours["precision"], p)
    assert np.allclose(ours["recall"], r)
    assert np.allclose(ours["f1"], f)
    assert np.allclose(ours["support"], support)
    assert m.macro_f1(gold, pred) == pytest.approx(f1_score(gold, pred, average="macro"))


def test_never_predicted_class_scores_zero_not_nan() -> None:
    gold = m.encode([S, C])
    pred = m.encode([S, S])  # contradicted never predicted
    scores = m.per_class(m.confusion_matrix(gold, pred))
    assert scores["precision"][1] == 0.0
    assert not np.isnan(scores["f1"]).any()


def test_flag_scores_treat_not_supported_as_positive() -> None:
    gold = m.encode([S, C, N, N])
    pred = m.encode([N, C, S, N])  # flags at 0,1,3; deserved at 1,2,3
    scores = m.flag_scores(gold, pred)
    assert scores["precision"] == pytest.approx(2 / 3)
    assert scores["recall"] == pytest.approx(2 / 3)


def test_ece_zero_when_confidence_matches_accuracy() -> None:
    # Ten predictions at confidence 0.8, eight of them correct.
    correct = np.array([True] * 8 + [False] * 2)
    assert m.expected_calibration_error(correct, np.full(10, 0.8)) == pytest.approx(0.0)


def test_ece_one_when_fully_confident_and_always_wrong() -> None:
    assert m.expected_calibration_error(np.zeros(5, dtype=bool), np.ones(5)) == pytest.approx(1.0)


def test_confidence_one_falls_in_the_last_bin() -> None:
    bins = m.reliability_bins(np.array([True]), np.array([1.0]))
    assert bins[-1]["count"] == 1
    assert sum(b["count"] for b in bins) == 1
