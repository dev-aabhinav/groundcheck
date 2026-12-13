"""Classification and calibration metrics, written out by hand so each is explainable.

Labels are encoded as integers 0, 1, 2 in the order of `LABELS`
(supported, contradicted, not_enough_info). Working on NumPy integer arrays
makes the bootstrap (which recomputes every metric ~1,000 times) fast.
"""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from groundcheck.schemas import Label

LABELS: tuple[Label, ...] = tuple(Label)
_INDEX = {label: i for i, label in enumerate(LABELS)}
K = len(LABELS)

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]


def encode(labels: Sequence[Label]) -> IntArray:
    """[Label.SUPPORTED, Label.NOT_ENOUGH_INFO] -> array([0, 2])."""
    return np.array([_INDEX[label] for label in labels], dtype=np.int64)


def confusion_matrix(gold: IntArray, pred: IntArray) -> IntArray:
    """K x K counts: row = gold label, column = predicted label.

    Trick: gold * K + pred gives each (gold, pred) pair a unique number in
    0..K*K-1; bincount counts them in one pass; reshape turns it into the grid.
    """
    counts = np.bincount(gold * K + pred, minlength=K * K)
    return counts.reshape(K, K)


def _safe_divide(numerator: FloatArray, denominator: FloatArray) -> FloatArray:
    # Precision of a class that was never predicted is 0/0. We report 0, the
    # same convention as scikit-learn's zero_division=0, instead of NaN.
    out = np.zeros_like(numerator, dtype=np.float64)
    np.divide(numerator, denominator, out=out, where=denominator > 0)
    return out


def per_class(cm: IntArray) -> dict[str, FloatArray]:
    """Precision, recall, F1 and support for every class, from a confusion matrix."""
    tp = np.diag(cm).astype(np.float64)  # correct predictions of each class
    predicted = cm.sum(axis=0).astype(np.float64)  # column sums: times we predicted it
    actual = cm.sum(axis=1).astype(np.float64)  # row sums: times it was the gold label
    precision = _safe_divide(tp, predicted)
    recall = _safe_divide(tp, actual)
    f1 = _safe_divide(2 * precision * recall, precision + recall)
    return {"precision": precision, "recall": recall, "f1": f1, "support": actual}


def accuracy(gold: IntArray, pred: IntArray) -> float:
    return float(np.mean(gold == pred)) if len(gold) else 0.0


def macro_f1(gold: IntArray, pred: IntArray) -> float:
    """Unweighted mean of the three per-class F1 scores (the headline metric).

    Macro, not micro: every label counts equally, so a verifier cannot score
    well by ignoring the rarer 'contradicted' class.
    """
    return float(per_class(confusion_matrix(gold, pred))["f1"].mean())


def flag_scores(gold: IntArray, pred: IntArray) -> dict[str, float]:
    """Treat 'not supported' (contradicted or not enough info) as the positive class.

    This is the product question: of the claims we flag, how many deserved it
    (precision), and of the claims that deserved a flag, how many we caught (recall)?
    """
    supported = _INDEX[Label.SUPPORTED]
    gold_flag = gold != supported
    pred_flag = pred != supported
    tp = float(np.sum(gold_flag & pred_flag))
    precision = tp / float(np.sum(pred_flag)) if np.any(pred_flag) else 0.0
    recall = tp / float(np.sum(gold_flag)) if np.any(gold_flag) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def reliability_bins(
    correct: NDArray[np.bool_], confidence: FloatArray, n_bins: int = 10
) -> list[dict[str, float]]:
    """Group predictions by confidence into equal-width bins and compare
    average confidence with actual accuracy in each bin (the data behind a
    reliability diagram)."""
    # Bin i covers [i/n, (i+1)/n); confidence 1.0 goes into the last bin.
    index = np.minimum((confidence * n_bins).astype(np.int64), n_bins - 1)
    bins = []
    for i in range(n_bins):
        mask = index == i
        count = int(mask.sum())
        bins.append(
            {
                "lower": i / n_bins,
                "upper": (i + 1) / n_bins,
                "count": count,
                "mean_confidence": float(confidence[mask].mean()) if count else 0.0,
                "accuracy": float(correct[mask].mean()) if count else 0.0,
            }
        )
    return bins


def expected_calibration_error(
    correct: NDArray[np.bool_], confidence: FloatArray, n_bins: int = 10
) -> float:
    """ECE: the average gap between confidence and accuracy, weighted by bin size.

    0 means perfectly calibrated ("80% sure" is right 80% of the time).
    """
    n = len(correct)
    if n == 0:
        return 0.0
    return float(
        sum(
            b["count"] / n * abs(b["accuracy"] - b["mean_confidence"])
            for b in reliability_bins(correct, confidence, n_bins)
        )
    )
