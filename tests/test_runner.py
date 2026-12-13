import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from groundcheck.evaluation.runner import compute_metrics, predict, record_run
from groundcheck.evaluation.types import EvalExample
from groundcheck.schemas import Label
from groundcheck.verifiers.base import VerifierResult


class EchoVerifier:
    """Fake verifier: predicts whatever label the claim text names."""

    name = "echo"
    version = "1"

    def params(self) -> dict[str, object]:
        return {}

    def verify(self, claim: str, evidence: Sequence[str]) -> VerifierResult:
        return VerifierResult(label=Label(claim), confidence=0.9, cost_usd=0.001)


def examples() -> list[EvalExample]:
    golds = [Label.SUPPORTED, Label.CONTRADICTED, Label.NOT_ENOUGH_INFO, Label.SUPPORTED]
    claims = ["supported", "contradicted", "supported", "supported"]  # third is wrong
    return [
        EvalExample(
            id=str(i),
            dataset="t",
            claim=c,
            evidence=("e",),
            label=g,
            group=f"g{i // 2}",
            subset="A" if i < 2 else "B",
        )
        for i, (c, g) in enumerate(zip(claims, golds, strict=True))
    ]


def test_compute_metrics_by_hand() -> None:
    result = compute_metrics(predict(examples(), EchoVerifier()), n_resamples=50)
    assert result["n_examples"] == 4 and result["n_groups"] == 2
    assert result["accuracy"]["value"] == pytest.approx(0.75)
    assert result["per_class"]["not_enough_info"]["recall"]["value"] == 0.0
    assert result["per_class"]["supported"]["support"] == 2
    assert result["confusion_matrix"]["rows_gold_columns_pred"] == [[2, 0, 0], [0, 1, 0], [1, 0, 0]]
    # confidence 0.9 everywhere, accuracy 0.75 -> ECE 0.15
    assert result["ece"]["value"] == pytest.approx(0.15)
    assert result["cost_usd_per_1000_claims"] == pytest.approx(1.0)
    assert result["by_subset"]["A"]["accuracy"] == 1.0
    assert result["by_subset"]["B"]["accuracy"] == 0.5


def test_record_run_writes_a_complete_folder(tmp_path: Path) -> None:
    kwargs = dict(
        examples=examples(),
        verifier=EchoVerifier(),
        dataset="t",
        split="dev",
        manifest=Path("eval/splits/t_dev.jsonl"),
        manifest_sha256="abc",
        command="test",
        results_dir=tmp_path,
        n_resamples=20,
    )
    first = record_run(**kwargs)  # type: ignore[arg-type]
    second = record_run(**kwargs)  # type: ignore[arg-type]
    assert first != second  # same-day rerun gets a new folder, never overwrites
    run = json.loads((first / "run.json").read_text())
    for key in ("date", "manifest", "verifier", "git", "command", "hardware", "metrics"):
        assert key in run
    assert len((first / "predictions.jsonl").read_text().splitlines()) == 4
    assert "Macro-F1" in (first / "summary.md").read_text()
