"""Choose the NLI verifier's model, precision, reading mode and thresholds on DEV only.

    uv run python eval/tune_nli.py

The rule below was written and committed before any NLI model was run on our data.

1. Candidates: DeBERTa-v3 NLI in three sizes (xsmall, small, base), each in
   full precision (fp32) and the maintainers' int8 export, each read in two
   modes (concat, max): 12 configurations.
2. For each configuration, pick the two thresholds (0.05 to 0.95 in steps of
   0.05) with the best mean macro-F1 over FEVER dev and RAGTruth dev, the
   same objective as the word-overlap baseline. Ties go to the first in grid
   order (lower thresholds).
3. Quantization: per size and mode, use int8 if its tuned mean macro-F1 is at
   most 0.01 below fp32's; otherwise keep fp32.
4. Default: among the remaining configurations, the best mean macro-F1; but if
   a configuration with lower mean model latency per claim is within 0.01 of
   that best, take the fastest such one.
5. Cascade (ADR 0027): with the default configuration, the escalation
   threshold is the largest value in 0.50, 0.55, ..., 0.95 that sends at most
   25% of all dev claims to the LLM judge.

Outputs: eval/configs/nli.json (read by groundcheck/verifiers/factory.py's test)
and eval/results/<date>_tuning_nli_dev/ (the full grid). Model scores are cached
in data/derived/nli_scores/ (git-ignored), so a re-run only applies the rules.
The test split is never touched here.
"""

import argparse
import dataclasses
import datetime as dt
import json
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
from common import CONFIGS_DIR, RAW_DIR, REPO, RESULTS_DIR, SPLITS_DIR, command_line

from groundcheck import __version__
from groundcheck.config import get_settings
from groundcheck.evaluation import metrics as m
from groundcheck.evaluation.datasets import load_split, manifest_path
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import sha256_of
from groundcheck.evaluation.splits import write_json
from groundcheck.evaluation.types import EvalExample
from groundcheck.retrieval.factory import DEFAULT_RANKER, make_ranker
from groundcheck.retrieval.models import NLIModel
from groundcheck.schemas import Label
from groundcheck.verifiers.evidence import EvidenceSelector, Selected
from groundcheck.verifiers.nli import MODES, Mode, NLIScores, NLIVerifier

DATASETS = ("fever", "ragtruth")
SIZES = ("xsmall", "small", "base")
PRECISIONS = {"fp32": "", "int8": "-int8"}
GRID = [round(0.05 * i, 2) for i in range(1, 20)]
QUANT_TOLERANCE = 0.01
SPEED_TOLERANCE = 0.01
ESCALATION_GRID = [round(0.5 + 0.05 * i, 2) for i in range(10)]
MAX_ESCALATION = 0.25
CACHE = REPO / "data" / "derived" / "nli_scores"


def selections(
    dataset: str, examples: list[EvalExample], selector: EvidenceSelector
) -> list[list[Selected]]:
    """Retrieval is the same for every model, so it runs once and is cached."""
    path = CACHE / f"selected_{dataset}_dev.jsonl"
    if path.exists():
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        return [[Selected(**s) for s in row["selected"]] for row in rows]
    out = []
    for ex in examples:
        out.append(selector.select(ex.claim, ex.evidence))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for ex, chosen in zip(examples, out, strict=True):
            row = {"id": ex.id, "selected": [dataclasses.asdict(s) for s in chosen]}
            f.write(json.dumps(row) + "\n")
    return out


def score_all(
    selector: EvidenceSelector,
    model: NLIModel,
    mode: Mode,
    dataset: str,
    examples: list[EvalExample],
    chosen: list[list[Selected]],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """P(entailment), P(contradiction) and model milliseconds per claim."""
    path = CACHE / f"{model.name}_{mode}_{dataset}_dev.json"
    if path.exists():
        cached = json.loads(path.read_text())
        return tuple(np.array(cached[k]) for k in ("entailment", "contradiction", "ms"))  # type: ignore[return-value]
    verifier = NLIVerifier(model.name, model, selector, mode=mode)
    e, c, ms = [], [], []
    for ex, sel in zip(examples, chosen, strict=True):
        start = time.perf_counter()
        s: NLIScores = verifier.score_selected(ex.claim, sel)
        ms.append((time.perf_counter() - start) * 1000)
        e.append(s.entailment)
        c.append(s.contradiction)
    write_json(path, {"entailment": e, "contradiction": c, "ms": ms})
    return np.array(e), np.array(c), np.array(ms)


SUPPORTED, CONTRADICTED, NEI = m.encode(
    [Label.SUPPORTED, Label.CONTRADICTED, Label.NOT_ENOUGH_INFO]
)


def labels_for(e: np.ndarray, c: np.ndarray, t_s: float, t_c: float) -> np.ndarray:
    """Vectorised nli.decide(): the larger passing score wins, else NEI."""
    support_ok, contra_ok = e >= t_s, c >= t_c
    pred = np.full(len(e), NEI)
    pred[support_ok] = SUPPORTED
    pred[contra_ok & (~support_ok | (c > e))] = CONTRADICTED
    return pred


def confidences(e: np.ndarray, c: np.ndarray, t_s: float, t_c: float) -> np.ndarray:
    pred = labels_for(e, c, t_s, t_c)
    return np.where(pred == SUPPORTED, e, np.where(pred == CONTRADICTED, c, 1 - np.maximum(e, c)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--smoke", type=int, metavar="N", help="first N examples, scratch cache, nothing saved"
    )
    args = parser.parse_args()
    global CACHE
    if args.smoke:
        CACHE = Path(tempfile.mkdtemp(prefix="nli_smoke_"))
    settings = get_settings()
    # Recorded before any work: the code that runs is the code at this commit.
    git = git_state()
    selector = EvidenceSelector(make_ranker(DEFAULT_RANKER, settings.model_dir))
    data: dict[str, Any] = {}
    for dataset in DATASETS:
        examples = load_split(dataset, "dev", SPLITS_DIR, RAW_DIR)[: args.smoke or None]
        chosen = selections(dataset, examples, selector)
        data[dataset] = (examples, chosen, m.encode([ex.label for ex in examples]))

    configs: list[dict[str, Any]] = []
    for size in SIZES:
        for precision, suffix in PRECISIONS.items():
            model = NLIModel(f"nli-deberta-v3-{size}{suffix}", settings.model_dir)
            for mode in MODES:
                scored = {d: score_all(selector, model, mode, d, *data[d][:2]) for d in DATASETS}
                best: dict[str, Any] | None = None
                for t_s in GRID:
                    for t_c in GRID:
                        f1 = {
                            d: m.macro_f1(
                                data[d][2], labels_for(scored[d][0], scored[d][1], t_s, t_c)
                            )
                            for d in DATASETS
                        }
                        mean = (f1["fever"] + f1["ragtruth"]) / 2
                        if best is None or mean > best["mean_macro_f1"]:
                            best = {
                                "support_threshold": t_s,
                                "contradict_threshold": t_c,
                                "macro_f1": f1,
                                "mean_macro_f1": mean,
                            }
                assert best is not None
                ms = np.concatenate([scored[d][2] for d in DATASETS])
                configs.append(
                    {
                        "size": size,
                        "precision": precision,
                        "mode": mode,
                        "model": model.name,
                        **best,
                        "model_ms_mean": float(ms.mean()),
                        "model_ms_p95": float(np.percentile(ms, 95)),
                    }
                )
                print(
                    f"{model.name:28} {mode:6} mean F1 {best['mean_macro_f1']:.3f} "
                    f"t=({best['support_threshold']}, {best['contradict_threshold']}) "
                    f"{ms.mean():.0f} ms"
                )

    def find(size: str, precision: str, mode: str) -> dict[str, Any]:
        return next(
            c for c in configs if (c["size"], c["precision"], c["mode"]) == (size, precision, mode)
        )

    # Rule 3: int8 unless it loses more than QUANT_TOLERANCE.
    kept = []
    for size in SIZES:
        for mode in MODES:
            fp32, int8 = find(size, "fp32", mode), find(size, "int8", mode)
            loss = fp32["mean_macro_f1"] - int8["mean_macro_f1"]
            int8["quantization_loss"] = loss
            kept.append(int8 if loss <= QUANT_TOLERANCE else fp32)
    # Rule 4: best, or the fastest within SPEED_TOLERANCE of it.
    top = max(c["mean_macro_f1"] for c in kept)
    near = [c for c in kept if c["mean_macro_f1"] >= top - SPEED_TOLERANCE]
    default = min(near, key=lambda c: c["model_ms_mean"])
    # Per size, the best kept configuration: these become nli-xsmall/-small/-base.
    variants = {}
    for size in SIZES:
        own = max((c for c in kept if c["size"] == size), key=lambda c: c["mean_macro_f1"])
        variants[f"nli-{size}"] = {
            k: own[k] for k in ("model", "mode", "support_threshold", "contradict_threshold")
        }
    default_name = f"nli-{default['size']}"
    # Rule 5: escalation threshold for the cascade.
    best_model = NLIModel(default["model"], settings.model_dir)
    scored_default = [
        score_all(selector, best_model, default["mode"], d, *data[d][:2]) for d in DATASETS
    ]
    e = np.concatenate([s[0] for s in scored_default])
    c = np.concatenate([s[1] for s in scored_default])
    conf = confidences(e, c, default["support_threshold"], default["contradict_threshold"])
    gold_all = np.concatenate([data[d][2] for d in DATASETS])
    pred_all = labels_for(e, c, default["support_threshold"], default["contradict_threshold"])
    escalation: list[dict[str, Any]] = []
    for t in ESCALATION_GRID:
        low = conf < t
        escalation.append(
            {
                "escalate_below": t,
                "share_escalated": float(low.mean()),
                "nli_accuracy_kept": float((gold_all[~low] == pred_all[~low]).mean())
                if (~low).any()
                else None,
                "nli_accuracy_escalated": float((gold_all[low] == pred_all[low]).mean())
                if low.any()
                else None,
            }
        )
    allowed = [r for r in escalation if r["share_escalated"] <= MAX_ESCALATION]
    escalate_below = max(r["escalate_below"] for r in allowed) if allowed else None

    if args.smoke:
        print(f"smoke run: default {default_name}, escalate_below {escalate_below}; nothing saved")
        return
    today = dt.date.today().isoformat()
    record = {
        "kind": "tuning",
        "dataset": "nli_tuning",  # results_table.py skips this folder
        "verifier": "nli",
        "split": "dev",
        "date": today,
        "command": command_line(),
        "groundcheck_version": __version__,
        "git": git,
        "hardware": hardware(),
        "manifests": {
            d: {
                "path": str(manifest_path(SPLITS_DIR, d, "dev").relative_to(REPO)),
                "sha256": sha256_of(manifest_path(SPLITS_DIR, d, "dev")),
            }
            for d in DATASETS
        },
        "objective": "mean macro-F1 across FEVER dev and RAGTruth dev",
        "rules": {
            "quant_tolerance": QUANT_TOLERANCE,
            "speed_tolerance": SPEED_TOLERANCE,
            "max_escalation": MAX_ESCALATION,
            "threshold_grid": GRID,
        },
        "selection": {"ranker": DEFAULT_RANKER, "top_k": selector.top_k},
        "configs": configs,
        "variants": variants,
        "default": default_name,
        "escalation": escalation,
        "escalate_below": escalate_below,
    }
    out = RESULTS_DIR / f"{today}_tuning_nli_dev"
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "run.json", record)
    (out / "summary.md").write_text(summary(record))
    write_json(
        CONFIGS_DIR / "nli.json",
        {
            "verifier": "nli",
            "tuned_on": ["fever/dev", "ragtruth/dev"],
            "objective": record["objective"],
            "date": today,
            "command": command_line(),
            "run": str(out.relative_to(REPO)),
            "variants": variants,
            "default": default_name,
            "escalate_below": escalate_below,
        },
    )
    print(summary(record))


def summary(r: dict[str, Any]) -> str:
    grid = r["rules"]["threshold_grid"]
    lines = [
        "# NLI tuning on dev",
        "",
        f"- Date: {r['date']} · commit `{r['git']['commit'][:7]}` (dirty: {r['git']['dirty']})",
        f"- Command: `{r['command']}`",
        f"- Objective: {r['objective']}; thresholds {grid[0]} to {grid[-1]}",
        f"- Evidence: top {r['selection']['top_k']} passages per claim "
        f"from `{r['selection']['ranker']}`",
        f"- Hardware: {r['hardware'].get('cpu', '?')}",
        "",
        "| Model | Mode | Support t | Contradict t | FEVER dev macro-F1 | RAGTruth dev macro-F1 "
        "| Mean | int8 loss vs fp32 | Model ms/claim (mean, p95) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in r["configs"]:
        loss = f"{c['quantization_loss']:+.3f}" if "quantization_loss" in c else "–"
        lines.append(
            f"| {c['model']} | {c['mode']} | {c['support_threshold']} "
            f"| {c['contradict_threshold']} | {c['macro_f1']['fever']:.3f} "
            f"| {c['macro_f1']['ragtruth']:.3f} | {c['mean_macro_f1']:.3f} | {loss} "
            f"| {c['model_ms_mean']:.0f} / {c['model_ms_p95']:.0f} |"
        )
    lines += [
        "",
        f"**Default:** `{r['default']}` = {r['variants'][r['default']]}",
        "",
        "Per-size variants: "
        + ", ".join(f"`{k}` = {v['model']} ({v['mode']})" for k, v in r["variants"].items()),
        "",
        "## Cascade escalation (default configuration, both dev splits)",
        "",
        "| Escalate below | Share escalated | NLI accuracy on kept | NLI accuracy on escalated |",
        "|---|---|---|---|",
    ]
    for e in r["escalation"]:
        kept = "–" if e["nli_accuracy_kept"] is None else f"{e['nli_accuracy_kept']:.3f}"
        esc = "–" if e["nli_accuracy_escalated"] is None else f"{e['nli_accuracy_escalated']:.3f}"
        lines.append(f"| {e['escalate_below']} | {e['share_escalated']:.3f} | {kept} | {esc} |")
    lines += [
        "",
        f"Chosen escalation threshold: {r['escalate_below']}. These are dev numbers after "
        "tuning on dev, so they are optimistic; test numbers come from `run_eval.py`.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()
