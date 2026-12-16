# Benchmarks

Latency and cost benchmarks. Each run writes `bench/results/<date>_<name>/` with `run.json` (every request's timing, hardware, git state, command) and `summary.md`.

| Script | What it measures |
|---|---|
| `api_latency.py` | End-to-end `POST /check` time (in-process FastAPI, real NLI verifier, in-memory backends) on real RAGTruth QA answers, first with an empty verdict cache (cold), then repeated (warm). Excludes network time and URL fetching. Model load time is reported separately (models already downloaded). |

Rules: numbers quoted in docs come from a saved run here; hardware is named with every number.
