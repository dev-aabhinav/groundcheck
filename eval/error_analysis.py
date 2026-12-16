"""Why does the default verifier miss supported claims on RAGTruth dev? (M8)

    uv run python eval/error_analysis.py                 # write the analysis run
    uv run python eval/error_analysis.py --print-sample  # show the hand-labelling sample

Desk analogy: the editor-in-chief pulls the fact-checker's wrong calls from
last month's (dev) drafts and sorts them into piles before deciding what to
change. Only DEV is read here; the test split is never opened.

The biggest error by far is gold "supported" -> predicted "not enough info".
Each such error is sorted into the first pile that fits, by rules that need
no judgement:

1. single_passage_supports: one selected passage on its own gets
   P(entailment) >= 0.5 from the same model, but the joined premise does not
   pass the support threshold. The evidence was found; joining it with four
   other passages hid it.
2. junk_passages: at least half of the selected passages have no real words
   (fewer than two words of two or more letters), e.g. "{" or "},", which
   happens when a JSON source is cut into sentences.
3. other: neither of the above. A random sample of these is labelled by hand
   (eval/error_analysis/ragtruth_dev_sample.json; the labels are the
   developer's judgement and are reported as such).

Model scores come from the tuning cache (data/derived/nli_scores/, rebuilt by
eval/tune_nli.py's functions if missing), so this script and the tuning use
exactly the same retrieval and model outputs.
"""

import argparse
import datetime as dt
import json
import random
import re
from collections import Counter
from typing import Any

import numpy as np
from common import RAW_DIR, RESULTS_DIR, SPLITS_DIR, command_line
from tune_nli import CACHE, score_all, selections

from groundcheck import __version__
from groundcheck.config import get_settings
from groundcheck.evaluation.datasets import load_split
from groundcheck.evaluation.runner import git_state
from groundcheck.evaluation.splits import write_json
from groundcheck.retrieval.factory import DEFAULT_RANKER, make_ranker
from groundcheck.retrieval.models import NLIModel
from groundcheck.schemas import Label
from groundcheck.verifiers.evidence import EvidenceSelector, Selected
from groundcheck.verifiers.factory import DEFAULT_NLI, NLI_CONFIGS, NLIConfig
from groundcheck.verifiers.nli import NLIScores, decide

SINGLE_PASSAGE_ENTAILS = 0.5
SAMPLE_SIZE = 30
SAMPLE_SEED = 0
SAMPLE_FILE = RESULTS_DIR.parent / "error_analysis" / "ragtruth_dev_sample.json"
WORD = re.compile(r"[A-Za-z]{2,}")


def has_words(text: str) -> bool:
    return len(WORD.findall(text)) >= 2


def categorise(single_best: float, selected: list[Selected]) -> str:
    if single_best >= SINGLE_PASSAGE_ENTAILS:
        return "single_passage_supports"
    junk = sum(not has_words(s.text) for s in selected)
    if selected and junk * 2 >= len(selected):
        return "junk_passages"
    return "other"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print-sample", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    git = git_state()
    config = NLI_CONFIGS[DEFAULT_NLI]
    selector = EvidenceSelector(make_ranker(DEFAULT_RANKER, settings.model_dir))
    model = NLIModel(config.model, settings.model_dir)
    examples = load_split("ragtruth", "dev", SPLITS_DIR, RAW_DIR)
    chosen = selections("ragtruth", examples, selector)
    # concat: the default's own scores; max: best single passage, same model.
    e_cat, c_cat, _ = score_all(selector, model, "concat", "ragtruth", examples, chosen)
    e_max, _, _ = score_all(selector, model, "max", "ragtruth", examples, chosen)

    rows: list[dict[str, Any]] = []
    for i, ex in enumerate(examples):
        pred = decide_label(float(e_cat[i]), float(c_cat[i]), config)
        row = {
            "id": ex.id,
            "group": ex.group,
            "subset": ex.subset,
            "gold": ex.label.value,
            "pred": pred,
            "entailment_joined": round(float(e_cat[i]), 4),
            "contradiction_joined": round(float(c_cat[i]), 4),
            "entailment_best_single": round(float(e_max[i]), 4),
            "passages_without_words": sum(not has_words(s.text) for s in chosen[i]),
            "category": None,
        }
        if ex.label is Label.SUPPORTED and pred != Label.SUPPORTED.value:
            row["category"] = categorise(float(e_max[i]), chosen[i])
        rows.append(row)

    misses = [r for r in rows if r["category"]]
    others = [r for r in misses if r["category"] == "other"]
    sample = random.Random(SAMPLE_SEED).sample(others, min(SAMPLE_SIZE, len(others)))
    if args.print_sample:
        by_id = {ex.id: (ex, sel) for ex, sel in zip(examples, chosen, strict=True)}
        for r in sample:
            ex, sel = by_id[r["id"]]
            print(f"### {r['id']} ({r['subset']}) E={r['entailment_joined']}")
            print(f"claim: {ex.claim}")
            for s in sel:
                print("  -", s.text[:240].replace("\n", " "))
        return

    hand = json.loads(SAMPLE_FILE.read_text()) if SAMPLE_FILE.exists() else None
    if hand is not None and sorted(hand["labels"]) != sorted(r["id"] for r in sample):
        raise SystemExit(f"{SAMPLE_FILE} does not cover this sample; relabel it")

    date = dt.date.today().isoformat()
    out = RESULTS_DIR / f"{date}_error_analysis_ragtruth_dev"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "errors.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    record = {
        "command": command_line(),
        "date": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git": git,
        "groundcheck_version": __version__,
        "dataset": "ragtruth",
        "split": "dev",
        "verifier": DEFAULT_NLI,
        "model": config.model,
        "score_cache": str(CACHE.relative_to(RESULTS_DIR.parents[1])),
        "rules": {
            "single_passage_entails": SINGLE_PASSAGE_ENTAILS,
            "word": WORD.pattern,
            "sample_size": SAMPLE_SIZE,
            "sample_seed": SAMPLE_SEED,
        },
        "counts": counts(rows, misses),
        "hand_labels": Counter(v["category"] for v in hand["labels"].values()) if hand else None,
    }
    write_json(out / "run.json", record)
    (out / "summary.md").write_text(summary(record))
    print(f"wrote {out}")


def decide_label(e: float, c: float, config: NLIConfig) -> str:
    """The default's own decision rule (nli.decide) on cached scores."""
    result = decide(
        NLIScores(e, c, None, None, ()),
        config.support_threshold,
        config.contradict_threshold,
        DEFAULT_NLI,
    )
    return result.label.value


def counts(rows: list[dict[str, Any]], misses: list[dict[str, Any]]) -> dict[str, Any]:
    subsets = sorted({r["subset"] for r in rows})
    out: dict[str, Any] = {}
    for subset in [*subsets, "all"]:
        here = [r for r in rows if subset in ("all", r["subset"])]
        miss = [r for r in misses if subset in ("all", r["subset"])]
        gold_supported = sum(r["gold"] == "supported" for r in here)
        out[subset] = {
            "claims": len(here),
            "gold_supported": gold_supported,
            "missed_supported": len(miss),
            "by_category": dict(sorted(Counter(r["category"] for r in miss).items())),
            "median_best_single_entailment_of_misses": float(
                np.median([r["entailment_best_single"] for r in miss])
            )
            if miss
            else None,
        }
    return out


def summary(record: dict[str, Any]) -> str:
    c = record["counts"]
    cats = ["single_passage_supports", "junk_passages", "other"]
    lines = [
        "# Error analysis: default verifier on RAGTruth dev",
        "",
        f"Verifier `{record['verifier']}` ({record['model']}, joined premise). "
        f"Commit `{record['git']['commit'][:7]}`, dirty {record['git']['dirty']}. "
        "Dev only; the test split was not opened.",
        "",
        "Missed supported claims (gold supported, predicted not supported), sorted by rule:",
        "",
        "| Subset | Claims | Gold supported | Missed | " + " | ".join(cats) + " |",
        "|---|---|---|---|" + "---|" * len(cats),
    ]
    for subset, v in c.items():
        by = v["by_category"]
        lines.append(
            f"| {subset} | {v['claims']} | {v['gold_supported']} | {v['missed_supported']} | "
            + " | ".join(str(by.get(k, 0)) for k in cats)
            + " |"
        )
    lines += [
        "",
        f"single_passage_supports: one selected passage alone gets P(entailment) >= "
        f"{SINGLE_PASSAGE_ENTAILS} from the same model. junk_passages: at least half the "
        "selected passages have fewer than two real words. other: the rest.",
        "",
    ]
    if record["hand_labels"]:
        n = sum(record["hand_labels"].values())
        lines += [
            f"Hand labels for a random sample of {n} 'other' misses (developer's judgement, "
            f"see `{SAMPLE_FILE.relative_to(RESULTS_DIR.parents[1])}`):",
            "",
            "| Hand label | Count |",
            "|---|---|",
            *[f"| {k} | {v} |" for k, v in sorted(record["hand_labels"].items())],
            "",
        ]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
