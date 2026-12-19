# Runbook

How to run, check and fix GroundCheck. The public website is a $0 static deployment with no live API ([ADR 0035](adr/0035-zero-cost-deployment.md)); deployment steps are in [DEPLOYMENT.md](../DEPLOYMENT.md). The API sections apply to local and container runs, and to a hosted API if one is turned on later.

## Start

```bash
cp .env.example .env    # optional; safe defaults without it
docker compose up --build
```

Without Docker (Redis and Postgres optional; the API falls back to memory without them):

```bash
uv sync
uv run uvicorn api.main:app --port 8000
```

Outside Docker, the first `/ready` or `/check` downloads the pinned models into `GROUNDCHECK_MODEL_DIR` (default `models/`) and loads them. The Docker image has the two default models baked in (`api/prefetch_models.py`) and runs with `HF_HUB_OFFLINE=1`: it never downloads at start, and is ready in about 2 s.

## Is it healthy?

```bash
curl -s localhost:8000/health   # process up
curl -s localhost:8000/ready    # backends in use, verifier, today's spend
```

`/ready` with `"status": "degraded"` means Redis or Postgres was unreachable at start-up; the field says which and why.

## Settings that matter in operation

| Variable | Default | Effect |
|---|---|---|
| `GROUNDCHECK_DEMO_MODE` | `true` | `true`: never call a paid API |
| `GROUNDCHECK_LLM_API_KEY` | empty | needed for paid mode (with demo mode off) |
| `GROUNDCHECK_DAILY_BUDGET_USD` | `1.0` | daily cap on LLM spend, all workers together (Redis) |
| `GROUNDCHECK_RATE_LIMIT_PER_MINUTE` | `10` | checks per client per minute |
| `GROUNDCHECK_MAX_CONCURRENT_CHECKS` | `2` | checks running at once per process |
| `GROUNDCHECK_QUEUE_TIMEOUT_SECONDS` | `30` | wait for a slot before 503 |
| `GROUNDCHECK_TRUST_PROXY_HEADERS` | `false` | set `true` only behind our own reverse proxy |
| `GROUNDCHECK_CHECK_RETENTION_DAYS` | `30` | saved checks older than this are deleted at start-up |
| `GROUNDCHECK_CACHE_TTL_SECONDS` | `604800` | verdict cache lifetime |
| `GROUNDCHECK_CORS_ORIGINS` | `["http://localhost:3000"]` | browser origins allowed |

## Incidents

**Redis down.** `/ready` shows `memory (redis unavailable …)`. Checks still work; cache, rate limits and spend are per process until restart. Fix Redis, then restart the API (fallback is chosen at start-up). While degraded with paid mode on, each process has its own spend counter: turn paid mode off (`GROUNDCHECK_DEMO_MODE=true`) if several processes run.

**Postgres down.** New checks return `"id": null` (or are kept in memory if it was down at start). Fix Postgres and restart the API. No check result is lost for the caller; share links made while degraded die with the process.

**Many 429s.** Expected for one client above the limit. If every user gets 429 behind a proxy, `TRUST_PROXY_HEADERS` is probably `false`, so everyone shares the proxy's address. Set it to `true` only if the proxy overwrites `X-Forwarded-For`.

**503 busy.** Checks are waiting for CPU slots. Short term: fewer users or more instances. Do not raise `MAX_CONCURRENT_CHECKS` beyond the CPU count without measuring (see SYSTEM_DESIGN).

**Daily budget reached.** `/ready` shows `spent_today_usd ≥ daily_budget_usd`; reports note the fallback. It resets at 00:00 UTC. Raising the cap is a money decision for the owner.

**LLM key leaked or rotated.** Revoke it at the provider, set the new value in the host's secret store (never in git), restart. Check that `git log -p` holds no key.

**A URL never loads.** The report shows `fetch_error` (robots.txt disallows, non-public host, status, size, type, timeout). This is expected behaviour; the user can paste the page text instead.

**Slow first request after deploy.** The image loads its baked-in models on the first `/ready` or `/check` (about 1 s). Call `/ready` once after each deploy to warm up. Outside Docker the first call also downloads the models.

**Out of memory / container restarts.** The API needs about 680 MiB (measured: `bench/results/2026-12-19_container_footprint`). A 512 MB instance will be killed. Use 1 GB or more.

## The public website

**Deploy website job skipped.** The repository has no `VERCEL_TOKEN` secret. Add the three secrets (DEPLOYMENT.md) and re-run CI.

**Deploy website job failed after deploying.** The live-page checks after deployment failed: the site is up but a page is wrong or missing. Open the printed URL and look at the page named in the failing `grep`. To roll back, in Vercel → *Deployments*, pick the previous deployment and choose *Promote to Production* (instant, no rebuild).

**Eval smoke test failed.** The current code no longer reproduces the saved RAGTruth dev run (labels on the first 40 claims). Do not deploy until it is understood:
- If the change was intended (a new model or threshold), re-run the evaluations, commit the new runs, and point `eval/smoke_check.py` at the new dev run.
- Otherwise it is a regression.

**Vercel token leaked or expired.** Revoke it in Vercel → *Account Settings → Tokens*, create a new one, and update the `VERCEL_TOKEN` secret.

## Data

- Postgres table `checks`: `id`, `created_at`, `groundcheck_version`, `answer`, `groundedness`, `n_claims`, `report` (JSONB).
- Delete one check (e.g. on a user's request): `DELETE FROM checks WHERE id = '<id>';`
- Clear the verdict cache after a manual model swap (normally unnecessary, keys include the version): `redis-cli --scan --pattern 'verdict:*' | xargs -r redis-cli del`

## Tests against real services

```bash
docker compose up -d redis postgres
GROUNDCHECK_TEST_SERVICES=1 uv run pytest tests/test_backends.py
```

CI runs the same tests with Redis and Postgres service containers.
