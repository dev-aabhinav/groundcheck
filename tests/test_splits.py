from pathlib import Path

import pytest

from groundcheck.evaluation.splits import (
    proportional_counts,
    read_jsonl,
    sample_per_stratum,
    write_jsonl,
)


def test_proportional_counts_sum_to_n() -> None:
    assert proportional_counts({"a": 60, "b": 40}, 10) == {"a": 6, "b": 4}
    counts = proportional_counts({"a": 1, "b": 1, "c": 1}, 2)
    assert sum(counts.values()) == 2


def test_proportional_counts_rejects_oversampling() -> None:
    with pytest.raises(ValueError):
        proportional_counts({"a": 1}, 2)


ITEMS = [{"id": f"{i:02d}", "s": "x" if i % 3 else "y"} for i in range(30)]


def sample(items: list[dict[str, str]], seed: int) -> list[dict[str, str]]:
    return sample_per_stratum(items, lambda r: r["s"], lambda r: r["id"], {"x": 4, "y": 2}, seed)


def test_sampling_is_deterministic_and_ignores_input_order() -> None:
    assert sample(ITEMS, 13) == sample(list(reversed(ITEMS)), 13)
    chosen = sample(ITEMS, 13)
    assert [r["s"] for r in chosen].count("x") == 4
    assert chosen == sorted(chosen, key=lambda r: r["id"])


def test_different_seed_gives_different_sample() -> None:
    assert sample(ITEMS, 1) != sample(ITEMS, 2)


def test_sampling_more_than_a_stratum_holds_fails() -> None:
    with pytest.raises(ValueError):
        sample_per_stratum(ITEMS, lambda r: r["s"], lambda r: r["id"], {"y": 99}, 0)


def test_jsonl_round_trip(tmp_path: Path) -> None:
    rows = [{"b": 1, "a": "é"}, {"a": "x", "b": 2}]
    path = tmp_path / "sub" / "m.jsonl"
    write_jsonl(path, rows)
    assert read_jsonl(path) == rows
    assert path.read_text(encoding="utf-8").splitlines()[0] == '{"a": "é", "b": 1}'
