import numpy as np
import pytest

from groundcheck.evaluation.bootstrap import IndexArray, bootstrap, group_indices

VALUES = np.array([1.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 0.0])


def mean_metric(idx: IndexArray) -> dict[str, float]:
    return {"mean": float(VALUES[idx].mean())}


def test_group_indices_keep_first_seen_order() -> None:
    assert [g.tolist() for g in group_indices(["b", "a", "b"])] == [[0, 2], [1]]


def test_interval_contains_point_and_is_reproducible() -> None:
    groups = [str(i) for i in range(len(VALUES))]
    first = bootstrap(mean_metric, groups, n_resamples=200, seed=1)["mean"]
    second = bootstrap(mean_metric, groups, n_resamples=200, seed=1)["mean"]
    assert first == second
    assert first.value == pytest.approx(VALUES.mean())
    assert first.low <= first.value <= first.high


def test_constant_metric_has_zero_width_interval() -> None:
    result = bootstrap(lambda idx: {"one": 1.0}, ["a", "b", "c"], n_resamples=50)["one"]
    assert (result.low, result.value, result.high) == (1.0, 1.0, 1.0)


def test_resamples_keep_groups_whole() -> None:
    # Examples 0 and 1 form one group, so they must always be drawn together.
    def check(idx: IndexArray) -> dict[str, float]:
        assert np.sum(idx == 0) == np.sum(idx == 1)
        return {"n": float(len(idx))}

    bootstrap(check, ["pair", "pair", "x", "y"], n_resamples=100)


def test_empty_input_is_rejected() -> None:
    with pytest.raises(ValueError):
        bootstrap(mean_metric, [])
