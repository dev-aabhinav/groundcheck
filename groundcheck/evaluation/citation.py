"""Metrics for the per-citation support check (M5).

Desk analogy: the editor-in-chief re-checks old footnotes whose verdict is
known. For each footnote, did our desk say "this source backs the sentence"
when the human reviewers did, and "it does not" when they did not?

The question is binary: does the cited text support the claim? A verifier's
three labels collapse to "supports" (supported) and "does not support"
(contradicted or not enough info).

- Support precision: of the citations we accept, how many humans accepted.
- Support recall: of the citations humans accepted, how many we accept.
- Flag precision / recall: the same for the citations we reject (the ones the
  product would show as "this source does not back this sentence").
- Macro-F1: mean of the two F1 scores, the headline, as in ADR 0022.
- Citation precision (estimated vs human): the share of citations judged
  supporting. In the product this is the answer-level citation precision, so
  comparing our estimate with the human value shows the size of our bias.
"""

from collections.abc import Sequence
from typing import Any

import numpy as np

from groundcheck.evaluation.bootstrap import IndexArray, bootstrap
from groundcheck.evaluation.types import Prediction
from groundcheck.schemas import Label

BoolArray = np.ndarray[Any, np.dtype[np.bool_]]


def _f1(precision: float, recall: float) -> float:
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def binary_scores(gold: BoolArray, pred: BoolArray) -> dict[str, float]:
    """gold/pred: True where the citation supports the claim."""
    tp = float(np.sum(gold & pred))
    fp = float(np.sum(~gold & pred))
    fn = float(np.sum(gold & ~pred))
    tn = float(np.sum(~gold & ~pred))
    sp = tp / (tp + fp) if tp + fp else 0.0
    sr = tp / (tp + fn) if tp + fn else 0.0
    fp_ = tn / (tn + fn) if tn + fn else 0.0  # flag precision
    fr = tn / (tn + fp) if tn + fp else 0.0  # flag recall
    n = len(gold)
    return {
        "support_precision": sp,
        "support_recall": sr,
        "support_f1": _f1(sp, sr),
        "flag_precision": fp_,
        "flag_recall": fr,
        "flag_f1": _f1(fp_, fr),
        "macro_f1": (_f1(sp, sr) + _f1(fp_, fr)) / 2,
        "accuracy": (tp + tn) / n if n else 0.0,
        "estimated_citation_precision": float(pred.mean()) if n else 0.0,
        "human_citation_precision": float(gold.mean()) if n else 0.0,
    }


def citation_metrics(
    predictions: Sequence[Prediction], *, n_resamples: int = 1000, seed: int = 0
) -> dict[str, Any]:
    gold = np.array([p.gold is Label.SUPPORTED for p in predictions])
    pred = np.array([p.pred is Label.SUPPORTED for p in predictions])
    groups = [p.group for p in predictions]

    def stat(idx: IndexArray) -> dict[str, float]:
        return binary_scores(gold[idx], pred[idx])

    ci = bootstrap(stat, groups, n_resamples=n_resamples, seed=seed)
    latency = np.array([p.latency_ms for p in predictions])
    result: dict[str, Any] = {
        "n_examples": len(predictions),
        "n_groups": len(set(groups)),
        **{name: {"value": i.value, "ci_low": i.low, "ci_high": i.high} for name, i in ci.items()},
        "latency_ms_per_claim": {
            "mean": float(latency.mean()),
            "p50": float(np.percentile(latency, 50)),
            "p95": float(np.percentile(latency, 95)),
        },
        "cost_usd_per_1000_claims": 1000 * sum(p.cost_usd for p in predictions) / len(predictions),
        "bootstrap": {"resamples": n_resamples, "confidence": 0.95, "seed": seed, "unit": "group"},
        "by_subset": {},
    }
    for name in sorted({p.subset for p in predictions if p.subset is not None}):
        idx = np.array([i for i, p in enumerate(predictions) if p.subset == name])
        scores = binary_scores(gold[idx], pred[idx])
        result["by_subset"][name] = {
            "n_examples": len(idx),
            "macro_f1": scores["macro_f1"],
            "accuracy": scores["accuracy"],
            "estimated_citation_precision": scores["estimated_citation_precision"],
        }
    return result
