"""Evaluate one retrieval configuration on the FEVER retrieval benchmark.

    uv run python eval/run_retrieval_eval.py --ranker bm25 --split dev
    uv run python eval/run_retrieval_eval.py --ranker hybrid-rerank --split test --confirm-test

Rankers (all free and local):
    bm25                 keyword search
    dense-minilm         all-MiniLM-L6-v2 embeddings
    dense-bge            bge-small-en-v1.5 embeddings
    dense-bge-instruct   bge-small-en-v1.5 with its query instruction
    hybrid               bm25 + the chosen embedding model, fused with RRF
    hybrid-rerank        hybrid top 20, re-ranked by ms-marco-MiniLM-L6-v2
    bm25-rerank          bm25 top 20, re-ranked by the same cross-encoder
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from common import RAW_DIR, REPO, RESULTS_DIR, SPLITS_DIR, command_line

from groundcheck import __version__
from groundcheck.config import get_settings
from groundcheck.evaluation.datasets import fever_retrieval
from groundcheck.evaluation.retrieval import run_ranker, summarise
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import sha256_of
from groundcheck.evaluation.splits import write_json, write_jsonl
from groundcheck.retrieval.base import Ranker
from groundcheck.retrieval.bm25 import BM25Ranker
from groundcheck.retrieval.chunking import DEFAULT_WINDOW
from groundcheck.retrieval.dense import DenseRanker
from groundcheck.retrieval.hybrid import HybridRanker
from groundcheck.retrieval.models import CrossEncoder, Encoder
from groundcheck.retrieval.rerank import RerankRanker

RANKERS = (
    "bm25",
    "dense-minilm",
    "dense-bge",
    "dense-bge-instruct",
    "hybrid",
    "hybrid-rerank",
    "bm25-rerank",
)
# The embedding model used inside hybrid, chosen on dev (ADR 0025).
HYBRID_ENCODER = "bge-small-en-v1.5"
CROSS_ENCODER = "ms-marco-MiniLM-L6-v2"
RERANK_DEPTH = 20


def make_ranker(name: str, model_dir: Path) -> Ranker:
    def dense(model: str) -> DenseRanker:
        return DenseRanker(Encoder(model, model_dir))

    if name == "bm25":
        return BM25Ranker()
    if name == "dense-minilm":
        return dense("all-MiniLM-L6-v2")
    if name == "dense-bge":
        return dense("bge-small-en-v1.5")
    if name == "dense-bge-instruct":
        return dense("bge-small-en-v1.5+instruction")
    hybrid = HybridRanker([BM25Ranker(), dense(HYBRID_ENCODER)])
    if name == "hybrid":
        return hybrid
    cross = CrossEncoder(CROSS_ENCODER, model_dir)
    if name == "hybrid-rerank":
        return RerankRanker(hybrid, cross, depth=RERANK_DEPTH)
    if name == "bm25-rerank":
        return RerankRanker(BM25Ranker(), cross, depth=RERANK_DEPTH)
    raise ValueError(f"unknown ranker {name!r}")


def _summary(run: dict[str, Any]) -> str:
    m = run["metrics"]

    def fmt(key: str) -> str:
        i = m[key]
        return f"{i['value']:.3f} [{i['ci_low']:.3f}, {i['ci_high']:.3f}]"

    lat = m["latency_ms_per_request"]
    lines = [
        f"# retrieval / {run['split']} / {run['ranker']['name']}",
        "",
        f"Date: {run['date']} · {m['n_queries']} queries · "
        f"{m['mean_passages_per_request']:.1f} passages per request on average · "
        f"commit `{run['git']['commit'][:7]}`{' (dirty)' if run['git']['dirty'] else ''}",
        "",
        f"Command: `{run['command']}`",
        "",
        "| Metric | Value [95% CI] |",
        "|---|---|",
        *(f"| Hit@{k} | {fmt(f'hit@{k}')} |" for k in (1, 3, 5, 10)),
        *(f"| Evidence recall@{k} | {fmt(f'evidence_recall@{k}')} |" for k in (5, 10)),
        f"| MRR@10 | {fmt('mrr@10')} |",
        f"| Latency per request, mean / p50 / p95 | {lat['mean']:.1f} / {lat['p50']:.1f} / "
        f"{lat['p95']:.1f} ms |",
        "",
        f"Hardware: {run['hardware']['cpu']}, {run['hardware']['logical_cpus']} logical CPUs",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ranker", choices=RANKERS, required=True)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument("--confirm-test", action="store_true")
    parser.add_argument("--limit", type=int, help="first N queries only (smoke tests)")
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    if args.split == "test" and not args.confirm_test:
        sys.exit("refusing to run on the test split without --confirm-test")

    manifest = SPLITS_DIR / f"fever_retrieval_{args.split}.jsonl"
    meta = json.loads(manifest.with_suffix(".meta.json").read_text())
    pages_file = REPO / meta["pages_file"]
    if not pages_file.exists():
        sys.exit(f"{pages_file} missing: run `uv run python eval/prepare_retrieval.py`")
    if sha256_of(pages_file) != meta["pages_sha256"]:
        sys.exit(f"{pages_file} does not match the checksum in {manifest.name}.meta.json")
    examples = fever_retrieval.load(manifest, pages_file, args.split, RAW_DIR)
    if args.limit:
        examples = examples[: args.limit]

    ranker = make_ranker(args.ranker, get_settings().model_dir)
    started = dt.datetime.now(dt.UTC)
    rows = run_ranker(examples, ranker, DEFAULT_WINDOW)
    wall_seconds = (dt.datetime.now(dt.UTC) - started).total_seconds()
    run = {
        "date": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "fever_retrieval",
        "split": args.split,
        "manifest": {"path": str(manifest.relative_to(REPO)), "sha256": sha256_of(manifest)},
        "ranker": {"name": args.ranker, "class": ranker.name, "params": ranker.params()},
        "chunk_window": DEFAULT_WINDOW,
        "groundcheck_version": __version__,
        "git": git_state(),
        "command": command_line(),
        "hardware": hardware(),
        "wall_seconds": wall_seconds,
        "metrics": summarise(rows),
    }
    out = args.results_dir / f"{started:%Y-%m-%d}_retrieval_{args.split}_{args.ranker}"
    if out.exists():
        out = out.with_name(f"{out.name}_{started:%H%M%S}")
    write_json(out / "run.json", run)
    write_jsonl(out / "predictions.jsonl", rows)
    (out / "summary.md").write_text(_summary(run))
    print((out / "summary.md").read_text())
    print(f"results written to {out}")


if __name__ == "__main__":
    main()
