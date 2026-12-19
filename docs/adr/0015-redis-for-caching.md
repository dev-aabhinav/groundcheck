# 0015: Redis for caching verifier results

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M6: `groundcheck/verifiers/cache.py`, `api/backends.py`; fallbacks in ADR 0032)

## Context
The same claim–passage pairs recur (example gallery, repeated checks, popular answers). Re-running the NLI model or, worse, a paid LLM call for an identical pair wastes time and money.

## Decision
Cache verdicts in Redis, keyed by a hash of (verifier name and version, normalised claim text, passage text), with a time-to-live. The API uses Redis when `GROUNDCHECK_REDIS_URL` is reachable and degrades to "no cache" if not. Rate-limit counters (M6) live in Redis too.

## Alternatives considered
| Option | Why rejected |
|---|---|
| In-process LRU cache | Lost on restart and not shared between API workers or instances; fine as a later first-level cache. |
| No cache | Simplest, but every repeated paid call costs money; cache hit rate is a metric we want to report. |
| Postgres as cache | Works but slower and puts high-churn data in the system of record. |

## Consequences
One more service to run (in Docker Compose locally, a managed free tier in production, chosen in M9; in M9 the owner chose not to host the API, so production Redis waits for that, see ADR 0035). The key includes the verifier version, so upgrading a model never serves stale verdicts.

## How I would explain this in an interview
I cache at the claim–passage level because that is the unit of expensive work, and the key includes the model version so a new model never reuses old answers. Redis is shared across workers and also holds the rate-limit counters.
