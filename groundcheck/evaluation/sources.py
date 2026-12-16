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
# BeIR/fever: the full FEVER 2017 Wikipedia dump (5.4M page intros) as one parquet
# file. (The fever/fever parquet conversion on the Hub is truncated at about
# 3.7M pages, so it is not used.)
BEIR_FEVER_REVISION = "426aea4d30c65c041f093ae072e25fb5a0e64659"
# osunlp/AttributionBench: human labels for "does this cited evidence support
# this claim?" on answers from generative search systems (M5 citation check).
ATTRIBUTION_BENCH_REVISION = "62569e644f4186606f54f742178a4517431b42e1"

_FEVER_URL = f"https://huggingface.co/datasets/copenlu/fever_gold_evidence/resolve/{FEVER_REVISION}"
_RAGTRUTH_URL = f"https://raw.githubusercontent.com/ParticleMedia/RAGTruth/{RAGTRUTH_REVISION}"
_BEIR_FEVER_URL = f"https://huggingface.co/datasets/BeIR/fever/resolve/{BEIR_FEVER_REVISION}"
_ATTRIBUTION_URL = (
    f"https://huggingface.co/datasets/osunlp/AttributionBench/resolve/{ATTRIBUTION_BENCH_REVISION}"
)


@dataclass(frozen=True)
class RawFile:
    url: str
    sha256: str
    licence: str
    # "core" files are small and always downloaded; "wiki" (1.9 GB) is only
    # needed to build the retrieval benchmark (eval/prepare_retrieval.py);
    # "attribution" is downloaded by eval/run_citation_eval.py when first needed.
    group: str = "core"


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

RAW_FILES["beir_fever/corpus.parquet"] = RawFile(
    f"{_BEIR_FEVER_URL}/corpus/corpus-00000-of-00001.parquet",
    "9a5d5f46d47ab1ae1557a9fce2748d80b1c7ecfb534aae2c4ab04a61552c1e4b",
    "CC BY-SA 4.0 (BEIR); Wikipedia text CC BY-SA 3.0",
    group="wiki",
)

_ATTRIBUTION_LICENCE = (
    "Apache-2.0 (AttributionBench); built from ExpertQA (MIT), Stanford-GenSearch, "
    "AttributedQA, LFQA, HAGRID, BEGIN and AttrScore, which keep their own terms"
)
for _split, _file, _sha in (
    (
        "dev",
        "dev_all_subset_balanced.jsonl",
        "a744d1f84e621015f7a7e1941c3fb3f0838be767645dfb2ec784efd3133ab7d6",
    ),
    (
        "test",
        "test_all_subset_balanced.jsonl",
        "c2ff75dd4ea5cf12d86166ead66a96b42d5001a36daf02ff71303ef3317715a8",
    ),
    (
        "test_ood",
        "test_ood_all_subset_balanced.jsonl",
        "90d8f5363cec90197f80b3e896dad17e091a108a5bf282c3d515d48c9a01a934",
    ),
):
    RAW_FILES[f"attribution_bench/{_split}.jsonl"] = RawFile(
        f"{_ATTRIBUTION_URL}/{_file}", _sha, _ATTRIBUTION_LICENCE, group="attribution"
    )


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
