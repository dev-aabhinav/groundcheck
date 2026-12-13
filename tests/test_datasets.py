"""Dataset builders and loaders, run on tiny hand-written raw files."""

import json
from pathlib import Path
from typing import Any

import pytest

from groundcheck.evaluation.datasets import fever, ragtruth
from groundcheck.evaluation.splits import write_jsonl
from groundcheck.schemas import Label, Span
from groundcheck.text import is_claim_like


def fake_raw(
    monkeypatch: pytest.MonkeyPatch,
    module: Any,
    files: dict[str, list[dict[str, Any]]],
    tmp_path: Path,
) -> None:
    """Write fixture raw files and make `raw_path` return them (skipping checksums)."""
    for key, rows in files.items():
        write_jsonl(tmp_path / key, rows)
    monkeypatch.setattr(module, "raw_path", lambda key, raw_dir: tmp_path / key)


# ---------- FEVER ----------


def test_detokenize_and_page_title() -> None:
    assert fever.detokenize("Jackie -LRB- 2016 film -RRB- , by X .") == "Jackie (2016 film), by X."
    assert fever.detokenize("It is n't Bob 's") == "It isn't Bob's"
    assert fever.page_title("Jackie_-LRB-2016_film-RRB-") == "Jackie (2016 film)"


def test_evidence_texts_prepend_the_page_title() -> None:
    row = {"evidence": [["Uranium-235", "2", "It was discovered in 1935 ."]]}
    assert fever.evidence_texts(row) == ("Uranium-235: It was discovered in 1935.",)


def fever_row(i: int, label: str, claim: str, original_id: int) -> dict[str, Any]:
    return {
        "id": f"r{i}",
        "claim": claim,
        "label": label,
        "original_id": original_id,
        "evidence": [["Page", "0", f"Sentence {i} ."]],
        "verifiable": "x",
    }


def test_fever_build_drops_leaks_and_duplicates_then_loads(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    valid = [
        fever_row(1, "SUPPORTS", "A is B.", 1),
        fever_row(2, "SUPPORTS", "A is B.", 1),  # same original claim: duplicate
        fever_row(3, "REFUTES", "C is D.", 2),
        fever_row(4, "NOT ENOUGH INFO", "Leaked claim.", 3),
        fever_row(5, "NOT ENOUGH INFO", "E is F. ", 4),
    ]
    train = [fever_row(9, "SUPPORTS", "leaked   CLAIM.", 99)]  # matches after normalising
    fake_raw(monkeypatch, fever, {"fever/valid.jsonl": valid, "fever/train.jsonl": train}, tmp_path)

    manifest, stats = fever.build_manifest("dev", 3, seed=0, raw_dir=tmp_path)
    assert stats["dropped_leaked_claims"] == 1
    assert stats["rows_after_dedup"] == 3
    assert [r["id"] for r in manifest] == ["r1", "r3", "r5"]

    path = tmp_path / "fever_dev.jsonl"
    write_jsonl(path, manifest)
    examples = fever.load(path, tmp_path)
    assert [e.label for e in examples] == [
        Label.SUPPORTED,
        Label.CONTRADICTED,
        Label.NOT_ENOUGH_INFO,
    ]
    assert examples[2].claim == "E is F."  # trailing space stripped
    assert examples[0].group == "1"


def test_fever_load_detects_a_wrong_manifest_label(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    fake_raw(
        monkeypatch, fever, {"fever/valid.jsonl": [fever_row(1, "SUPPORTS", "A.", 1)]}, tmp_path
    )
    path = tmp_path / "fever_dev.jsonl"
    write_jsonl(path, [{"id": "r1", "original_id": 1, "label": "contradicted"}])
    with pytest.raises(ValueError, match="label mismatch"):
        fever.load(path, tmp_path)


# ---------- RAGTruth ----------


def span(kind: str, start: int, end: int) -> dict[str, Any]:
    return {"label_type": kind, "start": start, "end": end, "text": ""}


def test_sentence_label_precedence_and_boundaries() -> None:
    sentence = Span(start=10, end=20)
    assert ragtruth.sentence_label(sentence, []) is Label.SUPPORTED
    assert (
        ragtruth.sentence_label(sentence, [span("Evident Baseless Info", 15, 30)])
        is Label.NOT_ENOUGH_INFO
    )
    both = [span("Subtle Baseless Info", 10, 12), span("Subtle Conflict", 18, 25)]
    assert ragtruth.sentence_label(sentence, both) is Label.CONTRADICTED
    # Touching but not overlapping (half-open ranges): ignored.
    touching = [span("Evident Conflict", 0, 10), span("Evident Conflict", 20, 25)]
    assert ragtruth.sentence_label(sentence, touching) is Label.SUPPORTED


def test_is_claim_like() -> None:
    assert is_claim_like("The bar has street parking.")
    assert not is_claim_like("Sure thing!")
    assert not is_claim_like("Here is a short summary of it:")


def test_context_text_for_each_task() -> None:
    qa = {"task_type": "QA", "source_info": {"question": "q?", "passages": " p1 \n"}}
    summary = {"task_type": "Summary", "source_info": " Article. "}
    data = {"task_type": "Data2txt", "source_info": {"name": "Café"}}
    assert ragtruth.context_text(qa) == "p1"
    assert ragtruth.context_text(summary) == "Article."
    assert json.loads(ragtruth.context_text(data)) == {"name": "Café"}


def test_ragtruth_build_and_load(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    text = "The cafe opened in 1990. It serves vegan pizza daily. Sure!"
    responses: list[dict[str, Any]] = [
        {
            "id": "1",
            "source_id": "s1",
            "split": "train",
            "quality": "good",
            "response": text,
            "labels": [{"label_type": "Evident Conflict", "start": 19, "end": 23, "text": "1990"}],
        },
        {
            "id": "2",
            "source_id": "s1",
            "split": "train",
            "quality": "truncated",
            "response": text,
            "labels": [],
        },
        {
            "id": "3",
            "source_id": "s1",
            "split": "test",
            "quality": "good",
            "response": text,
            "labels": [],
        },
    ]
    sources = [
        {"source_id": "s1", "task_type": "Summary", "source_info": "The cafe opened in 1991."}
    ]
    fake_raw(
        monkeypatch,
        ragtruth,
        {"ragtruth/response.jsonl": responses, "ragtruth/source_info.jsonl": sources},
        tmp_path,
    )

    manifest, stats = ragtruth.build_manifest("dev", 1, seed=0, raw_dir=tmp_path)
    assert stats["eligible_responses"] == 1  # truncated and test responses excluded
    assert stats["dropped_fragments"] == 1  # "Sure!"
    assert [(r["id"], r["label"]) for r in manifest] == [
        ("1:0", "contradicted"),
        ("1:1", "supported"),
    ]

    path = tmp_path / "ragtruth_dev.jsonl"
    write_jsonl(path, manifest)
    examples = ragtruth.load(path, tmp_path)
    assert examples[0].claim == "The cafe opened in 1990."
    assert examples[0].evidence == ("The cafe opened in 1991.",)
    assert examples[0].group == "1" and examples[0].subset == "Summary"
