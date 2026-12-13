"""Bootstrap confidence intervals, resampling whole groups of related examples.

Analogy: we tested the fact-checker on 2,000 old drafts. A different random
2,000 would give a slightly different score. The bootstrap estimates how much,
by re-drawing the test set (with replacement) from itself many times and
watching how the score moves.
"""

from collections.abc import Callable, Sequence
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

IndexArray = NDArray[np.int64]


def group_indices(groups: Sequence[str]) -> list[IndexArray]:
    """Example positions for each group, in first-seen order."""
    positions: dict[str, list[int]] = {}
    for i, group in enumerate(groups):
        positions.setdefault(group, []).append(i)
    return [np.array(p, dtype=np.int64) for p in positions.values()]


class Interval(NamedTuple):
    value: float  # metric on the real evaluation set
    low: float  # lower bound of the confidence interval
    high: float  # upper bound


def bootstrap(
    metrics: Callable[[IndexArray], dict[str, float]],
    groups: Sequence[str],
    *,
    n_resamples: int = 1000,
    confidence: float = 0.95,
    seed: int = 0,
) -> dict[str, Interval]:
    """Point estimate and percentile confidence interval for several metrics at once.

    `metrics(indices)` computes every metric on the examples at `indices`
    (indices may repeat). Each resample draws as many *groups* as there are,
    with replacement, and keeps all examples of each drawn group. When every
    example is its own group this is the ordinary bootstrap.

    All metrics are computed on the same resamples, so their intervals are
    consistent with each other. Percentile method: the interval is the middle
    `confidence` share of the resampled values.
    """
    clusters = group_indices(groups)
    if not clusters:
        raise ValueError("cannot bootstrap an empty evaluation set")
    point = metrics(np.concatenate(clusters))
    rng = np.random.default_rng(seed)  # fixed seed: identical intervals on every run
    samples: dict[str, list[float]] = {name: [] for name in point}
    for _ in range(n_resamples):
        chosen = rng.integers(0, len(clusters), size=len(clusters))
        for name, value in metrics(np.concatenate([clusters[c] for c in chosen])).items():
            samples[name].append(value)
    tail = (1.0 - confidence) / 2 * 100
    result = {}
    for name, value in point.items():
        low, high = np.percentile(samples[name], [tail, 100 - tail])
        result[name] = Interval(value, float(low), float(high))
    return result
