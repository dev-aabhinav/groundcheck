"""Metrics for the site-type classifier on the hand-labelled credibility set.

Newsroom analogy: the editor-in-chief checks the archivist's notes against a
sample of cuttings whose kind of source a person has already written down.

Two questions matter more than plain accuracy:
- coverage: how often the rules say anything other than "other";
- precision when asserting: when the rules do name a type, how often a
  person agrees. A wrong confident label ("forum" for a ministry) is worse
  than an honest "other", which costs a source nothing in the score.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from groundcheck.credibility.domains import SiteType
from groundcheck.credibility.scorer import NEUTRAL, SITE_TYPE_POINTS, Level, level_for
from groundcheck.evaluation.bootstrap import IndexArray, bootstrap

OTHER = SiteType.OTHER.value


def type_level(site_type: str) -> str:
    """The level a source gets from its site type alone (URL only, no text)."""
    return level_for(NEUTRAL + SITE_TYPE_POINTS[SiteType(site_type)]).value


def _scores(gold: Sequence[str], pred: Sequence[str], idx: IndexArray) -> dict[str, float]:
    g = np.array(gold, dtype=object)[idx]
    p = np.array(pred, dtype=object)[idx]
    asserted = p != OTHER
    labels = sorted(set(g))
    f1s = []
    for label in labels:
        tp = float(np.sum((p == label) & (g == label)))
        fp = float(np.sum((p == label) & (g != label)))
        fn = float(np.sum((p != label) & (g == label)))
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
    gold_levels = np.array([type_level(x) for x in g], dtype=object)
    pred_levels = np.array([type_level(x) for x in p], dtype=object)
    return {
        "accuracy": float(np.mean(g == p)),
        "macro_f1": float(np.mean(f1s)),
        "coverage": float(np.mean(asserted)),
        # NaN when nothing was asserted in a resample; np.nanpercentile is not
        # needed because any real sample of this size asserts something.
        "precision_when_asserting": float(np.mean(g[asserted] == p[asserted]))
        if asserted.any()
        else float("nan"),
        "level_accuracy": float(np.mean(gold_levels == pred_levels)),
    }


def credibility_metrics(gold: Sequence[str], pred: Sequence[str]) -> dict[str, Any]:
    """Point values with 95% bootstrap intervals, per-class counts, confusions."""
    if len(gold) != len(pred) or not gold:
        raise ValueError("gold and pred must be non-empty and the same length")
    intervals = bootstrap(lambda idx: _scores(gold, pred, idx), [str(i) for i in range(len(gold))])
    per_class = {}
    for label in sorted(set(gold) | set(pred)):
        tp = sum(1 for g, p in zip(gold, pred, strict=True) if g == p == label)
        n_gold = sum(1 for g in gold if g == label)
        n_pred = sum(1 for p in pred if p == label)
        per_class[label] = {
            "n_gold": n_gold,
            "n_pred": n_pred,
            "precision": tp / n_pred if n_pred else None,
            "recall": tp / n_gold if n_gold else None,
        }
    confusions: dict[str, int] = {}
    for g, p in zip(gold, pred, strict=True):
        if g != p:
            confusions[f"{g} -> {p}"] = confusions.get(f"{g} -> {p}", 0) + 1
    return {
        "n_items": len(gold),
        **{
            name: {"value": i.value, "ci_low": i.low, "ci_high": i.high}
            for name, i in intervals.items()
        },
        "per_class": per_class,
        "confusions": dict(sorted(confusions.items(), key=lambda kv: (-kv[1], kv[0]))),
        "levels": [level.value for level in Level],
    }
