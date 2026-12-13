"""Pinned raw data files: where each one comes from, its licence and its checksum.

Pinning a revision (a git commit) and a SHA-256 checksum means every developer
and every CI run evaluates on byte-identical data. If an upstream file changes,
the checksum check fails loudly instead of silently changing our numbers.
"""

import hashlib
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

FEVER_REVISION = "a6b8d891d393e97a4efac791afffb2d7de5e57c6"  # copenlu/fever_gold_evidence
RAGTRUTH_REVISION = "c103204b9ce28d6bbad859304bf30de72b8ed8fe"  # ParticleMedia/RAGTruth

_FEVER_URL = f"https://huggingface.co/datasets/copenlu/fever_gold_evidence/resolve/{FEVER_REVISION}"
_RAGTRUTH_URL = f"https://raw.githubusercontent.com/ParticleMedia/RAGTruth/{RAGTRUTH_REVISION}"


@dataclass(frozen=True)
class RawFile:
    url: str
    sha256: str
    licence: str


RAW_FILES: dict[str, RawFile] = {
    "fever/train.jsonl": RawFile(
        f"{_FEVER_URL}/train.jsonl",
        "bfa7b19109af675e5ce914dd96779b6382ca5c8c60d32c38e26f0072dd32f1c1",
        "CC BY-SA 3.0",
    ),
    "fever/valid.jsonl": RawFile(
        f"{_FEVER_URL}/valid.jsonl",
        "5da0ccc0ccf77f974611de13f8aac6f78c6bba6293912835099eb6029baa85d9",
        "CC BY-SA 3.0",
    ),
    "fever/test.jsonl": RawFile(
        f"{_FEVER_URL}/test.jsonl",
        "3f4c9a9c6919f9a08af2ad2bcb9cc2be77a656169d93ff69a68fbd750c677b9e",
        "CC BY-SA 3.0",
    ),
    "ragtruth/response.jsonl": RawFile(
        f"{_RAGTRUTH_URL}/dataset/response.jsonl",
        "e4c2e4ac24fff676d8984cc61c35d791612fadc58015335d97dd632375e18073",
        "MIT",
    ),
    "ragtruth/source_info.jsonl": RawFile(
        f"{_RAGTRUTH_URL}/dataset/source_info.jsonl",
        "0dffc26ea9f3c1c3d7c7e8336b56ef1646e3cec876edffcca3c9c624d12d578b",
        "MIT",
    ),
}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        # Read in 1 MiB chunks so a 100 MB file never sits in memory at once.
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def raw_path(key: str, raw_dir: Path) -> Path:
    """Path of an already-downloaded raw file, after checking its checksum."""
    path = raw_dir / key
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run `uv run python eval/prepare_data.py`")
    if sha256_of(path) != RAW_FILES[key].sha256:
        raise ValueError(f"{path} does not match its pinned checksum; delete it and re-download")
    return path


def download(key: str, raw_dir: Path) -> Path:
    """Download one pinned file unless a verified copy already exists."""
    spec = RAW_FILES[key]
    target = raw_dir / key
    if target.exists() and sha256_of(target) == spec.sha256:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(spec.url, headers={"User-Agent": "groundcheck-eval"})
    with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    actual = sha256_of(partial)
    if actual != spec.sha256:
        partial.unlink()
        raise ValueError(f"checksum mismatch for {key}: expected {spec.sha256}, got {actual}")
    # Rename only after verification, so a half-finished download never looks valid.
    partial.replace(target)
    return target
