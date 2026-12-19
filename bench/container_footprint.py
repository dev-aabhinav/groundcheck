"""What the production container needs: image size, start time, memory, latency.

    uv run python bench/container_footprint.py --image groundcheck-api:m9

Desk analogy: before renting an office, measure the desk. Hosting plans are
sold by memory and CPU, so the plan has to be chosen from these numbers, not
from guesses.

The script starts the image with Docker next to throwaway Postgres and Redis
containers on a private network, exactly as in production (real backends,
models baked into the image, no network access to Hugging Face). It records:
- image size (uncompressed, and the compressed layers a registry stores);
- seconds from `docker run` to /health answering, and to /ready (verifier loaded);
- memory after start, and the peak while it serves 30 real RAGTruth QA answers
  (the bench/api_latency.py requests) one after another, sampled every 0.2 s;
- end-to-end latency of those requests over HTTP (cold verdict cache).
Results go to bench/results/<date>_container_footprint/. Every container it
starts is removed at the end.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from api_latency import requests_from_ragtruth

from groundcheck.evaluation.runner import git_state, hardware

REPO = Path(__file__).resolve().parents[1]
NET = "gc-footprint"
PORT = 8765


def sh(*args: str) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout.strip()


def mib(text: str) -> float:
    """'665.1MiB / 15.7GiB' -> 665.1"""
    value = text.split("/")[0].strip()
    for unit, factor in (("GiB", 1024.0), ("MiB", 1.0), ("KiB", 1 / 1024)):
        if value.endswith(unit):
            return float(value[: -len(unit)]) * factor
    raise ValueError(text)


def memory(name: str) -> float:
    return mib(sh("docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", name))


def http(path: str, body: dict[str, Any] | None = None, timeout: float = 120) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}", data=data, headers={"Content-Type": "application/json"}
    )
    # No proxy: the container is on this machine.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        return json.loads(response.read())


def wait_for(path: str, deadline: float) -> float:
    start = time.perf_counter()
    while time.perf_counter() - start < deadline:
        try:
            http(path, timeout=5)
            return time.perf_counter()
        except OSError:
            time.sleep(0.1)
    raise SystemExit(f"{path} did not answer within {deadline} s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--n", type=int, default=30)
    args = parser.parse_args()
    git = git_state()
    requests = requests_from_ragtruth(args.n)  # [{'body': {...}, ...}]
    names = ["gcf-api", "gcf-pg", "gcf-redis"]
    subprocess.run(["docker", "rm", "-f", *names], capture_output=True)
    subprocess.run(["docker", "network", "create", NET], capture_output=True)
    try:
        sh("docker", "run", "-d", "--name", "gcf-redis", "--network", NET, "redis:7-alpine")
        sh(
            "docker", "run", "-d", "--name", "gcf-pg", "--network", NET,
            "-e", "POSTGRES_USER=gc", "-e", "POSTGRES_PASSWORD=gc", "-e", "POSTGRES_DB=gc",
            "postgres:16-alpine",
        )  # fmt: skip
        for _ in range(100):  # wait for Postgres to accept connections
            if (
                subprocess.run(["docker", "exec", "gcf-pg", "pg_isready", "-U", "gc"]).returncode
                == 0
            ):
                break
            time.sleep(0.2)
        started = time.perf_counter()
        sh(
            "docker", "run", "-d", "--name", "gcf-api", "--network", NET,
            "-p", f"127.0.0.1:{PORT}:8000", "-e", "GROUNDCHECK_ENV=prod",
            "-e", "GROUNDCHECK_DATABASE_URL=postgresql://gc:gc@gcf-pg:5432/gc",
            "-e", "GROUNDCHECK_REDIS_URL=redis://gcf-redis:6379/0",
            "-e", "GROUNDCHECK_RATE_LIMIT_PER_MINUTE=1000",
            args.image,
        )  # fmt: skip
        health_s = wait_for("/health", 120) - started
        ready = http("/ready")
        ready_s = time.perf_counter() - started
        idle_mib = memory("gcf-api")

        peak = [idle_mib]
        done = threading.Event()

        def sample() -> None:
            while not done.is_set():
                try:
                    peak.append(memory("gcf-api"))
                except subprocess.CalledProcessError:
                    return  # the container is gone; main() reports the failure
                time.sleep(0.2)

        sampler = threading.Thread(target=sample)
        sampler.start()
        latencies = []
        claims = 0
        for body in requests:
            t = time.perf_counter()
            report = http("/check", body["body"])
            latencies.append(time.perf_counter() - t)
            claims += len(report["report"]["claims"])  # CheckResponse: {id, report}
        done.set()
        sampler.join()
        after_mib = memory("gcf-api")
    finally:
        subprocess.run(["docker", "rm", "-f", *names], capture_output=True)
        subprocess.run(["docker", "network", "rm", NET], capture_output=True)

    inspect = json.loads(sh("docker", "image", "inspect", args.image))[0]
    compressed = sh("docker", "images", "--format", "{{.Size}}", args.image)
    record = {
        "kind": "container_footprint",
        "date": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": f"uv run python bench/container_footprint.py --image {args.image}",
        "git": git,
        "hardware": hardware(),
        "image": {
            "tag": args.image,
            "id": inspect["Id"][:19],
            "size_mb_uncompressed": round(inspect["Size"] / 1e6, 1),
            "docker_images_size": compressed,
        },
        "ready": ready,
        "start_seconds": {"health": round(health_s, 2), "ready": round(ready_s, 2)},
        "memory_mib": {
            "after_ready": round(idle_mib, 1),
            "peak_during_checks": round(max(peak), 1),
            "after_checks": round(after_mib, 1),
            "samples": len(peak),
        },
        "requests": {
            "n": len(requests),
            "claims": claims,
            "latency_s_mean": round(statistics.mean(latencies), 3),
            "latency_s_p50": round(statistics.median(latencies), 3),
            "latency_s_max": round(max(latencies), 3),
        },
    }
    today = dt.date.today().isoformat()
    out = REPO / "bench" / "results" / f"{today}_container_footprint"
    out.mkdir(parents=True, exist_ok=True)
    (out / "run.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    (out / "summary.md").write_text(summary(record))
    print((out / "summary.md").read_text())


def summary(r: dict[str, Any]) -> str:
    m, q, s = r["memory_mib"], r["requests"], r["start_seconds"]
    return "\n".join(
        [
            "# Production container footprint",
            "",
            f"Image `{r['image']['tag']}` ({r['image']['id']}), commit "
            f"`{r['git']['commit'][:7]}`, dirty {r['git']['dirty']}. {r['date']}.",
            f"Hardware: {r['hardware']['cpu']}, {r['hardware']['logical_cpus']} logical CPUs.",
            "Real Postgres 16 and Redis 7 containers; models baked into the image.",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Image size (uncompressed) | {r['image']['size_mb_uncompressed']} MB |",
            f"| `docker images` size | {r['image']['docker_images_size']} |",
            f"| Start to /health | {s['health']} s |",
            f"| Start to /ready (verifier loaded) | {s['ready']} s |",
            f"| Memory after /ready | {m['after_ready']} MiB |",
            f"| Peak memory during {q['n']} checks | {m['peak_during_checks']} MiB |",
            f"| Memory after the checks | {m['after_checks']} MiB |",
            f"| Checks: claims checked | {q['claims']} |",
            f"| Check latency mean / p50 / max | {q['latency_s_mean']} / {q['latency_s_p50']} / "
            f"{q['latency_s_max']} s |",
            "",
            "Memory is `docker stats` (cgroup usage, includes page cache of the model "
            "files), sampled every 0.2 s, so short spikes between samples can be missed.",
            "",
        ]
    )


if __name__ == "__main__":
    main()
