"""Paths and fixed settings shared by the eval scripts."""

import shlex
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW_DIR = REPO / "data" / "raw"  # git-ignored downloads
SPLITS_DIR = REPO / "eval" / "splits"  # committed manifests
RESULTS_DIR = REPO / "eval" / "results"  # committed run folders
CONFIGS_DIR = REPO / "eval" / "configs"  # committed tuned settings

SEED = 13  # one fixed seed for every sample, so splits are reproducible
FEVER_SIZES = {"dev": 1000, "test": 2000}  # claims
RAGTRUTH_RESPONSES_PER_TASK = {"dev": 50, "test": 150}  # x 3 tasks; sentences vary


def command_line() -> str:
    """The exact command that started this script, for the run record."""
    script = Path(sys.argv[0]).resolve().relative_to(REPO)
    return shlex.join(["uv", "run", "python", str(script), *sys.argv[1:]])
