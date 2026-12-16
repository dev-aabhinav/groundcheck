import hashlib
from pathlib import Path

import pytest

from groundcheck.evaluation import sources


def test_sha256_of_matches_hashlib(tmp_path: Path) -> None:
    path = tmp_path / "f.txt"
    path.write_bytes(b"groundcheck")
    assert sources.sha256_of(path) == hashlib.sha256(b"groundcheck").hexdigest()


def test_raw_path_requires_download(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="prepare_data"):
        sources.raw_path("fever/valid.jsonl", tmp_path)


def test_raw_path_rejects_modified_file(tmp_path: Path) -> None:
    path = tmp_path / "fever" / "valid.jsonl"
    path.parent.mkdir()
    path.write_text("not the real file")
    with pytest.raises(ValueError, match="checksum"):
        sources.raw_path("fever/valid.jsonl", tmp_path)


def test_every_pinned_file_has_a_full_checksum_and_licence() -> None:
    for spec in sources.RAW_FILES.values():
        assert len(spec.sha256) == 64
        assert spec.licence
        revisions = (
            sources.FEVER_REVISION,
            sources.RAGTRUTH_REVISION,
            sources.BEIR_FEVER_REVISION,
            sources.ATTRIBUTION_BENCH_REVISION,
        )
        assert any(r in spec.url for r in revisions)
        assert spec.group in ("core", "wiki", "attribution")
