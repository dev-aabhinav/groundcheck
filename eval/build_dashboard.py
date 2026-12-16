"""Build the web dashboard's data file from saved evaluation runs.

    uv run python eval/build_dashboard.py          # writes web/src/data/evaluation.json
    uv run python eval/build_dashboard.py --check  # exit 1 if the file is out of date

Newsroom analogy: the editor-in-chief's wall chart. Every number on it is
copied, by this script, from a filed test report (a run.json); nothing is
typed by hand, so the chart cannot drift from the records.

Only **test** (and test_ood) runs are shown: dev runs were used to make
choices, so their scores are optimistic. Each row links to its run folder,
commit and date. The output is deterministic (sorted keys, no timestamps),
so `--check` can tell whether the committed file matches the runs.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from common import REPO, RESULTS_DIR

OUT = REPO / "web" / "src" / "data" / "evaluation.json"
BENCH = REPO / "bench" / "results" / "2026-12-16_api_latency" / "run.json"

# (run folder, row label, is the product default?)
Row = tuple[str, str, bool]

VERIFIERS: list[Row] = [
    ("majority", "Majority class", False),
    ("word_overlap", "Word overlap (baseline)", False),
    ("nli-xsmall", "NLI xsmall int8 (default)", True),
    ("nli-xsmall-hybrid", "NLI xsmall int8, hybrid reading (opt-in, M8)", False),
    ("nli-small", "NLI small int8", False),
    ("nli-base", "NLI base int8", False),
]
RANKERS: list[Row] = [
    ("bm25", "BM25", False),
    ("dense-minilm", "Dense MiniLM", False),
    ("dense-bge", "Dense BGE", False),
    ("dense-bge-instruct", "Dense BGE + instruction", False),
    ("hybrid", "Hybrid (BM25 + dense, RRF)", False),
    ("bm25-rerank", "BM25 + cross-encoder (default)", True),
    ("hybrid-rerank", "Hybrid + cross-encoder", False),
]
CITATION: list[Row] = [
    ("word_overlap", "Word overlap (baseline)", False),
    ("nli-xsmall", "NLI xsmall int8 (default)", True),
    ("nli-base", "NLI base int8", False),
]


def load(folder: str) -> dict[str, Any]:
    run: dict[str, Any] = json.loads((RESULTS_DIR / folder / "run.json").read_text())
    return run


def interval(metric: dict[str, float]) -> dict[str, float]:
    """A value with its 95% bootstrap interval, rounded for display."""
    return {k: round(metric[k], 4) for k in ("value", "ci_low", "ci_high")}


def provenance(folder: str, run: dict[str, Any]) -> dict[str, Any]:
    return {
        "run": f"eval/results/{folder}",
        "commit": run["git"]["commit"][:7],
        "date": run["date"][:10],
        "command": run["command"],
    }


def verification_table(dataset: str, title: str, description: str) -> dict[str, Any]:
    rows = []
    for name, label, default in VERIFIERS:
        folder = next(RESULTS_DIR.glob(f"*_{dataset}_test_{name}")).name
        run = load(folder)
        m = run["metrics"]
        rows.append(
            {
                "label": label,
                "default": default,
                "cells": {
                    "macro_f1": interval(m["macro_f1"]),
                    "flag_recall": interval(m["flag_not_supported"]["recall"]),
                    "flag_precision": interval(m["flag_not_supported"]["precision"]),
                    "accuracy": interval(m["accuracy"]),
                    "ece": interval(m["ece"]),
                    "latency_ms": round(m["latency_ms_per_claim"]["p50"], 2),
                },
                **provenance(folder, run),
            }
        )
    n = load(next(RESULTS_DIR.glob(f"*_{dataset}_test_majority")).name)["metrics"]["n_examples"]
    return {
        "id": f"verification_{dataset}",
        "title": title,
        "description": description,
        "split": f"test, {n:,} claims",
        "columns": [
            {"key": "macro_f1", "label": "Macro-F1", "format": "score", "chart": True},
            {"key": "flag_recall", "label": "Problems caught (flag recall)", "format": "score"},
            {"key": "flag_precision", "label": "Flags that are right", "format": "score"},
            {"key": "accuracy", "label": "Accuracy", "format": "score"},
            {"key": "ece", "label": "Calibration error (ECE, lower is better)", "format": "score"},
            {"key": "latency_ms", "label": "Latency p50 (ms / claim)", "format": "ms"},
        ],
        "rows": rows,
    }


def retrieval_table() -> dict[str, Any]:
    rows = []
    for name, label, default in RANKERS:
        folder = f"2026-12-13_retrieval_test_{name}"
        run = load(folder)
        m = run["metrics"]
        rows.append(
            {
                "label": label,
                "default": default,
                "cells": {
                    "hit@5": interval(m["hit@5"]),
                    "evidence_recall@5": interval(m["evidence_recall@5"]),
                    "mrr@10": interval(m["mrr@10"]),
                    "latency_ms": round(m["latency_ms_per_request"]["p50"], 2),
                },
                **provenance(folder, run),
            }
        )
    n = load("2026-12-13_retrieval_test_bm25")["metrics"]["n_queries"]
    return {
        "id": "retrieval",
        "title": "Evidence retrieval",
        "description": (
            "Can the researcher find the sentences a FEVER claim needs, among about 50 "
            "passages? hit@5: all gold sentences are in the top 5."
        ),
        "split": f"test, {n:,} claims",
        "columns": [
            {"key": "hit@5", "label": "hit@5", "format": "score", "chart": True},
            {"key": "evidence_recall@5", "label": "Evidence recall@5", "format": "score"},
            {"key": "mrr@10", "label": "MRR@10", "format": "score"},
            {"key": "latency_ms", "label": "Latency p50 (ms / claim)", "format": "ms"},
        ],
        "rows": rows,
    }


def citation_table(split: str, title: str, description: str) -> dict[str, Any]:
    rows = []
    n = 0
    human: dict[str, float] = {}
    for name, label, default in CITATION:
        folder = f"2026-12-16_citation_{split}_{name}"
        run = load(folder)
        m = run["metrics"]
        n = m["n_examples"]
        human = interval(m["human_citation_precision"])
        rows.append(
            {
                "label": label,
                "default": default,
                "cells": {
                    "macro_f1": interval(m["macro_f1"]),
                    "flag_recall": interval(m["flag_recall"]),
                    "estimated_citation_precision": interval(m["estimated_citation_precision"]),
                },
                **provenance(folder, run),
            }
        )
    return {
        "id": f"citation_{split}",
        "title": title,
        "description": description
        + f" Human-judged citation precision on this split: {human['value']:.3f}.",
        "split": f"{split.replace('_', ' ')}, {n:,} citations",
        "columns": [
            {"key": "macro_f1", "label": "Macro-F1", "format": "score", "chart": True},
            {"key": "flag_recall", "label": "Bad citations caught (recall)", "format": "score"},
            {
                "key": "estimated_citation_precision",
                "label": "Estimated citation precision",
                "format": "score",
            },
        ],
        "rows": rows,
    }


def single_run_table(
    folder: str, table_id: str, title: str, description: str, label: str,
    split: str, columns: list[tuple[str, str]],
) -> dict[str, Any]:  # fmt: skip
    run = load(folder)
    m = run["metrics"]
    return {
        "id": table_id,
        "title": title,
        "description": description,
        "split": split,
        "columns": [
            {"key": key, "label": name, "format": "score", "chart": i == 0}
            for i, (key, name) in enumerate(columns)
        ],
        "rows": [
            {
                "label": label,
                "default": True,
                "cells": {key: interval(m[key]) for key, _ in columns},
                **provenance(folder, run),
            }
        ],
    }


def calibration() -> dict[str, Any]:
    """Reliability bins of the default verifier on FEVER test."""
    folder = "2026-12-15_fever_test_nli-xsmall"
    run = load(folder)
    bins = [
        {
            "lower": b["lower"],
            "upper": b["upper"],
            "count": b["count"],
            "accuracy": round(b["accuracy"], 4) if b["count"] else None,
            "mean_confidence": round(b["mean_confidence"], 4) if b["count"] else None,
        }
        for b in run["metrics"]["reliability_bins"]
    ]
    cm = run["metrics"]["confusion_matrix"]
    return {
        "title": "Is the default verifier's confidence honest? (FEVER test)",
        "bins": bins,
        "ece": interval(run["metrics"]["ece"]),
        "confusion": {
            "labels": cm["labels"],
            "rows_gold_columns_pred": cm["rows_gold_columns_pred"],
        },
        **provenance(folder, run),
    }


def latency() -> dict[str, Any]:
    run = json.loads(BENCH.read_text())
    cold, warm = run["summary"]["cold"], run["summary"]["warm"]
    return {
        "title": "End-to-end check latency (POST /check, in-process)",
        "n_requests": run["n_requests"],
        "hardware": f"{run['hardware']['cpu']}, {run['hardware']['logical_cpus']} logical CPUs",
        "cold": {k: round(cold[k], 3) for k in ("mean_s", "p50_s", "p95_s", "max_s")},
        "warm": {k: round(warm[k], 3) for k in ("mean_s", "p50_s", "p95_s", "max_s")},
        "claims_per_request": round(cold["mean_claims"], 1),
        "verifications_per_request": round(cold["mean_verifications"], 1),
        "ms_per_verification": round(cold["mean_ms_per_verification"], 1),
        "model_load_s": round(run["model_load_s"], 1),
        "run": "bench/results/2026-12-16_api_latency",
        "commit": run["git"]["commit"][:7],
        "date": run["date"][:10],
        "command": run["command"],
    }


NOT_MEASURED = [
    "LLM judge and cascade verifier (no paid API calls have been approved)",
    "LLM claim extractor on the hand-labelled set",
    "Accuracy of the product's per-source verdict (benchmarks give all evidence at once)",
    "Whole-answer citation statuses and citation recall",
    "Satire detection, text cues and agreement on real pages",
    "Throughput under concurrent requests, memory per process, real cache hit rate",
    "Quality of fetched-page text and of the suggested fixes",
    "Agreement between two human labellers",
]


def build() -> dict[str, Any]:
    extraction = load("2026-12-13_extraction_test_rule_based")["metrics"]
    tables = [
        verification_table(
            "fever",
            "Claim verification: FEVER",
            "Is a claim supported, contradicted, or not covered by Wikipedia evidence?",
        ),
        verification_table(
            "ragtruth",
            "Claim verification: RAGTruth",
            "Sentences of real AI answers checked against the passages they were written "
            "from; human annotators marked unsupported spans. Most sentences are supported, "
            "so always answering 'supported' has the best accuracy; on macro-F1 no method "
            "is clearly better than that (see docs/EVALUATION.md).",
        ),
        retrieval_table(),
        single_run_table(
            "2026-12-13_extraction_test_rule_based",
            "extraction",
            "Claim extraction",
            "Does the red pen underline the checkable statements a person marked? "
            "Precision: underlined units that match a gold claim.",
            "Rule-based splitter (default)",
            f"test, {extraction['n_answers']} answers, {extraction['n_gold_claims']} gold claims",
            [
                ("claim_precision", "Claim precision"),
                ("claim_recall", "Claim recall"),
                ("checkworthy_recall", "Check-worthy recall"),
            ],
        ),
        citation_table(
            "test",
            "Citation check: AttributionBench",
            "Does the cited text support the claim? Binary: supports / does not.",
        ),
        citation_table(
            "test_ood",
            "Citation check: AttributionBench, other datasets",
            "The same question on source datasets not used for tuning (out of distribution).",
        ),
        single_run_table(
            "2026-12-16_credibility_test",
            "credibility",
            "Source type (credibility rules)",
            "Hand-labelled real URLs. Coverage: how often the rules name a type at all; "
            "precision when asserting: how often a named type is right. Labels not yet "
            "reviewed by a second person.",
            "Site-type rules (default)",
            "test, 60 URLs",
            [
                ("accuracy", "Accuracy"),
                ("coverage", "Coverage"),
                ("precision_when_asserting", "Precision when asserting"),
                ("level_accuracy", "Level accuracy"),
            ],
        ),
    ]
    return {
        "note": (
            "Generated by eval/build_dashboard.py from saved run.json files. Test splits "
            "only, each run once after its method was fixed on dev. Intervals are 95% "
            "group bootstrap (1,000 resamples)."
        ),
        "tables": tables,
        "calibration": calibration(),
        "latency": latency(),
        "not_measured": NOT_MEASURED,
    }


def render(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the file is out of date")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    text = render(build())
    if args.check:
        if not args.out.exists() or args.out.read_text() != text:
            print(f"{args.out.relative_to(REPO)} is out of date; run eval/build_dashboard.py")
            sys.exit(1)
        print("dashboard data is up to date")
        return
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text)
    print(f"wrote {args.out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
