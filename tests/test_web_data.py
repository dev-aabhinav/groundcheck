"""The web app's data files must match the code and the saved runs.

The frontend reads three generated files. If any of them were edited by hand
or left stale, the site could show numbers or fields that no longer exist.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from api.export_openapi import OUT as OPENAPI_FILE
from api.export_openapi import render
from api.main import app
from groundcheck.report import CheckReport

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "web" / "src" / "data" / "examples.json"
CONSTRUCTED = REPO / "eval" / "gallery" / "constructed.json"


def test_openapi_file_matches_the_api() -> None:
    assert OPENAPI_FILE.read_text() == render(app.openapi()), (
        "run: uv run python -m api.export_openapi"
    )


def test_dashboard_data_matches_the_saved_runs() -> None:
    result = subprocess.run(
        [sys.executable, "eval/build_dashboard.py", "--check"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_gallery_reports_are_valid_and_match_their_inputs() -> None:
    data = json.loads(EXAMPLES.read_text())
    assert data["generated"]["dirty"] is False  # built from committed code
    constructed = {c["id"]: c for c in json.loads(CONSTRUCTED.read_text())}
    ids = [e["id"] for e in data["examples"]]
    assert len(ids) == len(set(ids))
    assert set(constructed) <= set(ids)
    for example in data["examples"]:
        report = CheckReport.model_validate(example["report"])
        assert len(report.disclaimers) == 3
        assert len(report.sources) == len(example["sources"])
        for claim in report.claims:
            # Spans must point into this answer, or the highlighting is wrong.
            assert claim.span.slice(example["answer"]).strip()
        if example["id"] in constructed:
            source = constructed[example["id"]]
            assert example["answer"] == source["answer"]
            assert example["sources"] == source["sources"]
        for label in example["human_labels"]:
            assert 0 <= label["start"] < label["end"] <= len(example["answer"])
