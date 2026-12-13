"""Run a verifier over an evaluation split and record everything about the run.

Every run writes a folder `eval/results/<date>_<dataset>_<split>_<verifier>/`:
- run.json          what was run, on what, where, how long, and all metrics
- predictions.jsonl one line per example (gold, prediction, confidence, latency)
- summary.md        human-readable table of the headline numbers
Any number we publish must point to one of these folders.
"""

import datetime as dt
import os
import platform
import subprocess
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from groundcheck import __version__
from groundcheck.evaluation import metrics as m
from groundcheck.evaluation.bootstrap import IndexArray, Interval, bootstrap
from groundcheck.evaluation.splits import write_json, write_jsonl
from groundcheck.evaluation.types import EvalExample, Prediction
from groundcheck.verifiers.base import Verifier


def predict(examples: Sequence[EvalExample], verifier: Verifier) -> list[Prediction]:
    predictions = []
    for ex in examples:
        # perf_counter is a monotonic high-resolution clock meant for timing
        # (time.time can jump if the system clock is adjusted).
        start = time.perf_counter()
        result = verifier.verify(ex.claim, ex.evidence)
        elapsed_ms = (time.perf_counter() - start) * 1000
        predictions.append(
            Prediction(
                id=ex.id,
                gold=ex.label,
                pred=result.label,
                confidence=result.confidence,
                latency_ms=elapsed_ms,
                cost_usd=result.cost_usd,
                group=ex.group,
                subset=ex.subset,
            )
        )
    return predictions


def _interval(i: Interval) -> dict[str, float]:
    return {"value": i.value, "ci_low": i.low, "ci_high": i.high}


def compute_metrics(
    predictions: Sequence[Prediction], *, n_resamples: int = 1000, seed: int = 0
) -> dict[str, Any]:
    """All metrics with 95% bootstrap confidence intervals (resampling by group)."""
    gold = m.encode([p.gold for p in predictions])
    pred = m.encode([p.pred for p in predictions])
    conf = np.array([p.confidence for p in predictions], dtype=np.float64)
    groups = [p.group for p in predictions]

    def all_metrics(idx: IndexArray) -> dict[str, float]:
        g, p, c = gold[idx], pred[idx], conf[idx]
        scores = m.per_class(m.confusion_matrix(g, p))
        out = {
            "accuracy": m.accuracy(g, p),
            "macro_f1": float(scores["f1"].mean()),
            "ece": m.expected_calibration_error(g == p, c),
        }
        for k, label in enumerate(m.LABELS):
            for name in ("precision", "recall", "f1"):
                out[f"{label.value}.{name}"] = float(scores[name][k])
        for name, value in m.flag_scores(g, p).items():
            out[f"flag.{name}"] = value
        return out

    ci = bootstrap(all_metrics, groups, n_resamples=n_resamples, seed=seed)
    cm = m.confusion_matrix(gold, pred)
    latency = np.array([p.latency_ms for p in predictions])
    result: dict[str, Any] = {
        "n_examples": len(predictions),
        "n_groups": len(set(groups)),
        "accuracy": _interval(ci["accuracy"]),
        "macro_f1": _interval(ci["macro_f1"]),
        "ece": _interval(ci["ece"]),
        "per_class": {
            label.value: {
                name: _interval(ci[f"{label.value}.{name}"])
                for name in ("precision", "recall", "f1")
            }
            | {"support": int(cm[k].sum())}
            for k, label in enumerate(m.LABELS)
        },
        "flag_not_supported": {
            name: _interval(ci[f"flag.{name}"]) for name in ("precision", "recall", "f1")
        },
        "confusion_matrix": {
            "labels": [label.value for label in m.LABELS],
            "rows_gold_columns_pred": cm.tolist(),
        },
        "reliability_bins": m.reliability_bins(gold == pred, conf),
        "latency_ms_per_claim": {
            "mean": float(latency.mean()),
            "p50": float(np.percentile(latency, 50)),
            "p95": float(np.percentile(latency, 95)),
        },
        "cost_usd_per_1000_claims": 1000 * sum(p.cost_usd for p in predictions) / len(predictions),
        "bootstrap": {"resamples": n_resamples, "confidence": 0.95, "seed": seed, "unit": "group"},
    }
    subsets = sorted({p.subset for p in predictions if p.subset is not None})
    if subsets:
        result["by_subset"] = {}
        for name in subsets:
            part = [p for p in predictions if p.subset == name]
            sg, sp = m.encode([p.gold for p in part]), m.encode([p.pred for p in part])
            result["by_subset"][name] = {
                "n_examples": len(part),
                "accuracy": m.accuracy(sg, sp),
                "macro_f1": m.macro_f1(sg, sp),
            }
    return result


def _git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _is_dirty() -> bool:
    """True if tracked files have uncommitted changes, i.e. the commit hash alone
    does not describe the code that ran. Untracked files (such as earlier
    results folders) do not count."""
    return bool(_git("status", "--porcelain", "--untracked-files=no"))


def git_state() -> dict[str, Any]:
    """Which code produced a run: commit hash and whether it had local edits."""
    return {"commit": _git("rev-parse", "HEAD"), "dirty": _is_dirty()}


def hardware() -> dict[str, Any]:
    cpu = platform.processor() or "unknown"
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():  # Linux: the real CPU model name
        for line in cpuinfo.read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    return {
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "platform": platform.platform(),
        "python": platform.python_version(),
    }


def _summary_markdown(run: dict[str, Any]) -> str:
    met = run["metrics"]

    def fmt(i: dict[str, float]) -> str:
        return f"{i['value']:.3f} [{i['ci_low']:.3f}, {i['ci_high']:.3f}]"

    verifier = run["verifier"]
    lines = [
        f"# {run['dataset']} / {run['split']} / {verifier['name']} v{verifier['version']}",
        "",
        f"Date: {run['date']} · n = {met['n_examples']} examples in {met['n_groups']} groups · "
        f"commit `{run['git']['commit'][:7]}`{' (dirty)' if run['git']['dirty'] else ''}",
        "",
        f"Command: `{run['command']}`",
        "",
        "| Metric | Value [95% CI] |",
        "|---|---|",
        f"| Macro-F1 | {fmt(met['macro_f1'])} |",
        f"| Accuracy | {fmt(met['accuracy'])} |",
        f"| Flag precision (not supported) | {fmt(met['flag_not_supported']['precision'])} |",
        f"| Flag recall (not supported) | {fmt(met['flag_not_supported']['recall'])} |",
        f"| ECE (lower is better) | {fmt(met['ece'])} |",
        f"| Latency per claim, mean / p95 | {met['latency_ms_per_claim']['mean']:.2f} / "
        f"{met['latency_ms_per_claim']['p95']:.2f} ms |",
        f"| Cost per 1,000 claims | ${met['cost_usd_per_1000_claims']:.4f} |",
        "",
        "| Label | Precision | Recall | F1 | Support |",
        "|---|---|---|---|---|",
    ]
    for label, s in met["per_class"].items():
        cells = [fmt(s["precision"]), fmt(s["recall"]), fmt(s["f1"]), str(s["support"])]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    lines += [
        "",
        f"Hardware: {run['hardware']['cpu']}, {run['hardware']['logical_cpus']} logical CPUs",
        "",
    ]
    return "\n".join(lines)


def record_run(
    *,
    examples: Sequence[EvalExample],
    verifier: Verifier,
    dataset: str,
    split: str,
    manifest: Path,
    manifest_sha256: str,
    command: str,
    results_dir: Path,
    n_resamples: int = 1000,
) -> Path:
    """Run `verifier` on `examples`, write the results folder, return its path."""
    started = dt.datetime.now(dt.UTC)
    predictions = predict(examples, verifier)
    wall_seconds = (dt.datetime.now(dt.UTC) - started).total_seconds()
    run = {
        "date": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": dataset,
        "split": split,
        "manifest": {"path": str(manifest), "sha256": manifest_sha256},
        "verifier": {
            "name": verifier.name,
            "version": verifier.version,
            "params": verifier.params(),
        },
        "groundcheck_version": __version__,
        "git": git_state(),
        "command": command,
        "hardware": hardware(),
        "wall_seconds": wall_seconds,
        "metrics": compute_metrics(predictions, n_resamples=n_resamples),
    }
    name = f"{started:%Y-%m-%d}_{dataset}_{split}_{verifier.name}"
    out = results_dir / name
    if out.exists():  # a second run on the same day gets a time suffix
        out = results_dir / f"{name}_{started:%H%M%S}"
    write_json(out / "run.json", run)
    write_jsonl(out / "predictions.jsonl", (p.model_dump(mode="json") for p in predictions))
    (out / "summary.md").write_text(_summary_markdown(run))
    return out
