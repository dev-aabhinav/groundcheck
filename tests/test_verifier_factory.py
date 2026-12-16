"""The verifier factory: names, safe defaults, and agreement with recorded tuning."""

import json
import os
from pathlib import Path

import pytest
from pydantic import SecretStr

from groundcheck.config import Settings
from groundcheck.verifiers import factory
from groundcheck.verifiers.majority import MajorityVerifier
from groundcheck.verifiers.word_overlap import WordOverlapVerifier

REPO = Path(__file__).resolve().parents[1]
CONFIGS = REPO / "eval" / "configs"


def test_constants_match_the_recorded_dev_tuning() -> None:
    """If someone retunes, the code must be updated too (and the other way round)."""
    overlap = json.loads((CONFIGS / "word_overlap.json").read_text())
    assert overlap["params"]["threshold"] == factory.WORD_OVERLAP_THRESHOLD
    nli = json.loads((CONFIGS / "nli.json").read_text())
    assert nli["default"] == factory.DEFAULT_NLI
    assert nli["escalate_below"] == factory.ESCALATE_BELOW
    as_dict = {
        name: {
            "model": c.model,
            "mode": c.mode,
            "support_threshold": c.support_threshold,
            "contradict_threshold": c.contradict_threshold,
        }
        for name, c in factory.NLI_CONFIGS.items()
    }
    hybrid = as_dict.pop("nli-xsmall-hybrid")
    assert nli["variants"] == as_dict
    # M8: no candidate won, so the default is unchanged; the opt-in hybrid
    # variant uses the thresholds its dev selection run chose.
    evidence = json.loads((CONFIGS / "evidence.json").read_text())
    assert evidence["winner"] is None and evidence["verifier"] == factory.DEFAULT_NLI
    run = json.loads((REPO / evidence["run"] / "run.json").read_text())
    row = next(c for c in run["candidates"] if c["name"] == "hybrid")
    assert hybrid == {
        "model": run["model"],
        "mode": row["mode"],
        "support_threshold": row["support_threshold"],
        "contradict_threshold": row["contradict_threshold"],
    }
    # The citation check reuses the default verifier; its own dev tuning kept
    # the default threshold, so the two must agree.
    citation = json.loads((CONFIGS / "citation.json").read_text())
    assert citation["base_verifier"] == factory.DEFAULT_NLI
    default = factory.NLI_CONFIGS[factory.DEFAULT_NLI]
    assert citation["support_threshold"] == default.support_threshold


def test_baselines_need_no_models(tmp_path: Path) -> None:
    settings = Settings(model_dir=tmp_path)
    assert isinstance(factory.make_verifier("majority", settings), MajorityVerifier)
    overlap = factory.make_verifier("word_overlap", settings)
    assert isinstance(overlap, WordOverlapVerifier) and overlap.threshold == 0.45
    with pytest.raises(ValueError, match="unknown verifier"):
        factory.make_verifier("oracle", settings)


def test_paid_verifiers_refuse_without_key_or_in_demo_mode() -> None:
    with pytest.raises(ValueError, match="API_KEY"):
        factory.make_llm_client(Settings(llm_api_key=None, demo_mode=False))
    with pytest.raises(ValueError, match="DEMO_MODE"):
        factory.make_llm_client(Settings(llm_api_key=SecretStr("k"), demo_mode=True))


@pytest.mark.skipif(
    os.environ.get("GROUNDCHECK_TEST_MODELS") != "1",
    reason="downloads models; set GROUNDCHECK_TEST_MODELS=1",
)
def test_default_is_nli_unless_paid_calls_are_allowed() -> None:
    verifier = factory.make_default_verifier(Settings(demo_mode=True, model_dir=REPO / "models"))
    assert verifier.name == factory.DEFAULT_NLI
