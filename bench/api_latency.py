"""End-to-end latency of POST /check on real AI answers, cold and warm cache.

    uv run python bench/api_latency.py            # 30 answers
    uv run python bench/api_latency.py --n 5      # quick look (not saved with --no-save)

Requests are real RAGTruth QA answers (our dev split's responses, MIT
licence) with each retrieved passage sent as a separate source, so "[i]"
style checks run against up to 3 sources. The API runs in-process
(FastAPI TestClient) with the real NLI verifier and in-memory backends, so
the numbers are model + pipeline + serialisation time, not network time.

Pass 1 starts with an empty verdict cache (cold); pass 2 repeats the same
requests (warm: every verdict is a cache hit). Results go to
bench/results/<date>_api_latency/ with hardware and git state.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from api.backends import Backends
from api.main import Services, create_app
from groundcheck.config import Settings
from groundcheck.evaluation.runner import git_state, hardware
from groundcheck.evaluation.sources import raw_path
from groundcheck.evaluation.splits import read_jsonl
from groundcheck.fetch import Fetcher
from groundcheck.verifiers.factory import make_verifier

REPO = Path(__file__).resolve().parents[1]

RAW = REPO / "data" / "raw"
_PASSAGE = re.compile(r"passage \d+:", re.IGNORECASE)


def requests_from_ragtruth(n: int) -> list[dict[str, Any]]:
    """The first n QA responses of our RAGTruth dev split, in manifest order."""
    wanted: list[str] = []
    for entry in read_jsonl(REPO / "eval" / "splits" / "ragtruth_dev.jsonl"):
        if entry["response_id"] not in wanted:
            wanted.append(entry["response_id"])
    responses = {r["id"]: r for r in read_jsonl(raw_path("ragtruth/response.jsonl", RAW))}
    sources = {s["source_id"]: s for s in read_jsonl(raw_path("ragtruth/source_info.jsonl", RAW))}
    out = []
    for rid in wanted:
        response = responses[rid]
        source = sources[response["source_id"]]
        if source["task_type"] != "QA":
            continue
        passages = [
            p.strip() for p in _PASSAGE.split(source["source_info"]["passages"]) if p.strip()
        ]
        out.append(
            {
                "response_id": rid,
                "body": {
                    "answer": response["response"][:5000],
                    "sources": [{"text": p[:50_000]} for p in passages[:5]],
                },
            }
        )
        if len(out) == n:
            break
    return out


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def summarise(rows: list[dict[str, Any]]) -> dict[str, float]:
    seconds = [r["seconds"] for r in rows]
    return {
        "mean_s": statistics.mean(seconds),
        "p50_s": statistics.median(seconds),
        "p95_s": percentile(seconds, 0.95),
        "max_s": max(seconds),
        "mean_claims": statistics.mean(r["claims"] for r in rows),
        "mean_verifications": statistics.mean(r["verifications"] for r in rows),
        "mean_ms_per_verification": 1000
        * sum(seconds)
        / max(1, sum(r["verifications"] for r in rows)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=30)
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()

    git = git_state()
    settings = Settings(rate_limit_per_minute=10_000)
    load_started = time.perf_counter()
    verifier = make_verifier("nli", settings)
    services = Services(
        settings=settings,
        backends=Backends.in_memory("benchmark"),
        verifier_factory=lambda: verifier,
        fetcher=Fetcher(),
    )
    requests = requests_from_ragtruth(args.n)
    passes: dict[str, list[dict[str, Any]]] = {"cold": [], "warm": []}
    with TestClient(create_app(services)) as client:
        client.get("/ready")  # loads the models before timing
        model_load_s = time.perf_counter() - load_started
        for name in passes:
            for item in requests:
                started = time.perf_counter()
                response = client.post("/check", json=item["body"])
                elapsed = time.perf_counter() - started
                response.raise_for_status()
                meta = response.json()["report"]["meta"]
                passes[name].append(
                    {
                        "response_id": item["response_id"],
                        "seconds": elapsed,
                        "claims": response.json()["report"]["summary"]["n_claims"],
                        "sources": len(item["body"]["sources"]),
                        "verifications": meta["cache_hits"] + meta["cache_misses"],
                        "cache_hits": meta["cache_hits"],
                    }
                )
    summaries = {name: summarise(rows) for name, rows in passes.items()}
    hw = hardware()
    run: dict[str, Any] = {
        "date": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "benchmark": "api_latency",
        "command": " ".join(["uv", "run", "python", "bench/api_latency.py", *sys.argv[1:]]),
        "git": git,
        "hardware": hw,
        "verifier": {
            "name": verifier.name,
            "version": verifier.version,
            "params": verifier.params(),
        },
        "n_requests": len(requests),
        "model_load_s": model_load_s,
        "summary": summaries,
        "requests": passes,
    }
    lines = [
        "# POST /check latency (in-process, real NLI, in-memory backends)",
        "",
        f"Date: {run['date']} · {len(requests)} RAGTruth QA answers · commit "
        f"`{git['commit'][:7]}`{' (dirty)' if git['dirty'] else ''}",
        "",
        f"Command: `{run['command']}`",
        "",
        f"Model load + warm-up: {model_load_s:.1f} s",
        "",
        "| Pass | Mean | p50 | p95 | Max | Claims / request | Verifications / request "
        "| ms / verification |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, s in summaries.items():
        lines.append(
            f"| {name} | {s['mean_s']:.2f} s | {s['p50_s']:.2f} s | {s['p95_s']:.2f} s | "
            f"{s['max_s']:.2f} s | {s['mean_claims']:.1f} | {s['mean_verifications']:.1f} | "
            f"{s['mean_ms_per_verification']:.1f} |"
        )
    lines += ["", f"Hardware: {hw['cpu']}, {hw['logical_cpus']} logical CPUs", ""]
    summary = "\n".join(lines)
    print(summary)
    if not args.no_save:
        out = REPO / "bench" / "results" / f"{run['date'][:10]}_api_latency"
        out.mkdir(parents=True, exist_ok=True)
        (out / "run.json").write_text(json.dumps(run, indent=1) + "\n")
        (out / "summary.md").write_text(summary)
        print(f"written to {out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
