"""Choose the support threshold for the citation check on AttributionBench DEV only.

    uv run python eval/tune_citation.py

Rule, committed before this script was first run:
- The model and reading mode stay those of the default verifier (ADR 0027);
  only the support threshold is tuned (0.05 to 0.95 in steps of 0.05), with
  the contradiction threshold fixed at the default's 0.95.
- Objective: macro-F1 of "supports / does not support" on AttributionBench dev.
- The citation check uses the tuned threshold only if it beats the default
  threshold's dev macro-F1 by at least 0.01; otherwise it uses the default.

Why a separate threshold may be needed: the default was tuned for three labels
on FEVER and RAGTruth, where most answer sentences are supported; a citation
is a single source, and AttributionBench is balanced 50/50.

Writes eval/configs/citation.json and eval/results/<date>_tuning_citation_dev/.
Scores are cached in data/derived/citation_scores/ (git-ignored).
"""

import datetime as dt
import json
import time
from typing import Any

import numpy as np
from common import CONFIGS_DIR, RAW_DIR, REPO, RESULTS_DIR, command_line
from tune_nli import SUPPORTED, labels_for

from groundcheck import __version__
from groundcheck.config import get_settings
from groundcheck.evaluation.citation import binary_scores
from groundcheck.evaluation.datasets import attribution_bench
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import RAW_FILES, download
from groundcheck.evaluation.splits import write_json
from groundcheck.schemas import Label
from groundcheck.verifiers.factory import DEFAULT_NLI, NLI_CONFIGS, make_verifier
from groundcheck.verifiers.nli import NLIVerifier

GRID = [round(0.05 * i, 2) for i in range(1, 20)]
MIN_GAIN = 0.01
CACHE = REPO / "data" / "derived" / "citation_scores"


def main() -> None:
    git = git_state()
    settings = get_settings()
    key = attribution_bench.raw_key("dev")
    download(key, RAW_DIR)
    examples = attribution_bench.load("dev", RAW_DIR)
    gold = np.array([ex.label is Label.SUPPORTED for ex in examples])
    config = NLI_CONFIGS[DEFAULT_NLI]

    cache = CACHE / f"{config.model}_{config.mode}_dev.json"
    if cache.exists():
        cached = json.loads(cache.read_text())
    else:
        verifier = make_verifier(DEFAULT_NLI, settings)
        assert isinstance(verifier, NLIVerifier)
        cached = {"entailment": [], "contradiction": [], "ms": []}
        for ex in examples:
            start = time.perf_counter()
            s = verifier.scores(ex.claim, ex.evidence)
            cached["ms"].append((time.perf_counter() - start) * 1000)
            cached["entailment"].append(s.entailment)
            cached["contradiction"].append(s.contradiction)
        write_json(cache, cached)
    e, c = np.array(cached["entailment"]), np.array(cached["contradiction"])

    def scores_at(t_s: float) -> dict[str, float]:
        pred = labels_for(e, c, t_s, config.contradict_threshold) == SUPPORTED
        return binary_scores(gold, pred)

    grid: list[dict[str, Any]] = [{"support_threshold": t, **scores_at(t)} for t in GRID]
    best = max(grid, key=lambda r: r["macro_f1"])
    default = {"support_threshold": config.support_threshold, **scores_at(config.support_threshold)}
    use_tuned = best["macro_f1"] >= default["macro_f1"] + MIN_GAIN
    chosen = best["support_threshold"] if use_tuned else config.support_threshold

    today = dt.date.today().isoformat()
    record = {
        "kind": "tuning",
        "dataset": "citation_tuning",  # results_table.py skips this folder
        "split": "dev",
        "date": today,
        "command": command_line(),
        "groundcheck_version": __version__,
        "git": git,
        "hardware": hardware(),
        "data": {"file": key, "sha256": RAW_FILES[key].sha256},
        "model": config.model,
        "mode": config.mode,
        "contradict_threshold": config.contradict_threshold,
        "objective": "macro-F1 of supports / does not support on AttributionBench dev",
        "min_gain": MIN_GAIN,
        "default": default,
        "best": best,
        "use_tuned": use_tuned,
        "support_threshold": chosen,
        "model_ms_mean": float(np.mean(cached["ms"])),
        "grid": grid,
    }
    out = RESULTS_DIR / f"{today}_tuning_citation_dev"
    write_json(out / "run.json", record)
    lines = [
        "# Citation-check threshold tuning on AttributionBench dev",
        "",
        f"- Date: {today} · commit `{git['commit'][:7]}` (dirty: {git['dirty']})",
        f"- Command: `{record['command']}`",
        f"- Model: {config.model} ({config.mode}); contradiction threshold "
        f"{config.contradict_threshold}; n = {len(examples)}",
        "",
        "| Support threshold | Macro-F1 | Support P | Support R | Flag P | Flag R |",
        "|---|---|---|---|---|---|",
    ]
    for r in grid:
        lines.append(
            f"| {r['support_threshold']} | {r['macro_f1']:.3f} | {r['support_precision']:.3f} "
            f"| {r['support_recall']:.3f} | {r['flag_precision']:.3f} | {r['flag_recall']:.3f} |"
        )
    lines += [
        "",
        f"Default threshold {config.support_threshold}: macro-F1 {default['macro_f1']:.3f}. "
        f"Best {best['support_threshold']}: {best['macro_f1']:.3f}. "
        f"Chosen for the citation check: **{chosen}** "
        f"({'tuned' if use_tuned else 'default kept'}; rule: gain of at least {MIN_GAIN}).",
        "",
    ]
    (out / "summary.md").write_text("\n".join(lines))
    write_json(
        CONFIGS_DIR / "citation.json",
        {
            "check": "citation",
            "tuned_on": ["attribution_bench/dev"],
            "objective": record["objective"],
            "date": today,
            "command": record["command"],
            "run": str(out.relative_to(REPO)),
            "base_verifier": DEFAULT_NLI,
            "support_threshold": chosen,
        },
    )
    print("\n".join(lines))


if __name__ == "__main__":
    main()
