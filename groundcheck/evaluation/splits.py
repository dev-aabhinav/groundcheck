"""Deterministic sampling and the manifest files that freeze each split.

A manifest is a JSONL file listing exactly which examples are in a split (ids,
spans, labels). Manifests are committed to git; raw data is not. Anyone can
download the pinned raw files and rebuild the identical evaluation set.
"""

import json
import random
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any, TypeVar

T = TypeVar("T")


def proportional_counts(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Split n across strata in proportion to their sizes (largest-remainder rounding).

    Example: sizes {a: 60, b: 40}, n = 10 -> {a: 6, b: 4}. Rounding leftovers go
    to the strata with the largest fractional parts, so counts always sum to n.
    """
    total = sum(sizes.values())
    if n > total:
        raise ValueError(f"cannot sample {n} items from {total}")
    exact = {k: n * size / total for k, size in sizes.items()}
    counts = {k: int(v) for k, v in exact.items()}
    leftovers = sorted(exact, key=lambda k: (exact[k] - counts[k], k), reverse=True)
    for k in leftovers[: n - sum(counts.values())]:
        counts[k] += 1
    return counts


def sample_per_stratum(
    items: Sequence[T],
    stratum: Callable[[T], str],
    item_id: Callable[[T], str],
    counts: dict[str, int],
    seed: int,
) -> list[T]:
    """Draw counts[s] items at random from each stratum s, reproducibly.

    Items are sorted by id before sampling, so the result depends only on the
    data and the seed, never on file order. The output is sorted by id too.
    """
    rng = random.Random(seed)
    by_stratum: dict[str, list[T]] = {}
    for item in sorted(items, key=item_id):
        by_stratum.setdefault(stratum(item), []).append(item)
    chosen: list[T] = []
    for name in sorted(counts):
        pool = by_stratum.get(name, [])
        if counts[name] > len(pool):
            raise ValueError(f"stratum {name!r} has {len(pool)} items, need {counts[name]}")
        chosen.extend(rng.sample(pool, counts[name]))
    return sorted(chosen, key=item_id)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            # sort_keys: identical content -> identical bytes -> clean git diffs.
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
