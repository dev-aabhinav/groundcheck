"""Dataset builders (raw data -> frozen manifest) and loaders (manifest -> examples)."""

from pathlib import Path

from groundcheck.evaluation.datasets import fever, ragtruth
from groundcheck.evaluation.types import EvalExample

DATASETS = ("fever", "ragtruth")
SPLITS = ("dev", "test")


def manifest_path(splits_dir: Path, dataset: str, split: str) -> Path:
    return splits_dir / f"{dataset}_{split}.jsonl"


def load_split(dataset: str, split: str, splits_dir: Path, raw_dir: Path) -> list[EvalExample]:
    """Load the frozen examples of one dataset split."""
    manifest = manifest_path(splits_dir, dataset, split)
    if dataset == "fever":
        return fever.load(manifest, raw_dir)
    if dataset == "ragtruth":
        return ragtruth.load(manifest, raw_dir)
    raise ValueError(f"unknown dataset {dataset!r}; choose from {DATASETS}")
