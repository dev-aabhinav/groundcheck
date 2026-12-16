# 0032: Redis and Postgres behind small interfaces with in-memory fallbacks; fixed-window rate limit, shared daily budget, concurrency cap

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M6

## Context
The API needs a verdict cache (ADR 0015), saved checks for share links (ADR 0016), per-client rate limits and a global daily cap on LLM spend. It runs CPU-bound models, so too many simultaneous checks slow everyone down. A demo on free hosting must survive a Redis or Postgres outage, and tests must not need either server.

## Decision
- **Four small protocols** (`Cache`, `RateLimiter`, `SpendLedger`, `CheckStore`) with Redis/Postgres implementations and in-memory ones. `connect()` uses the real servers when reachable at start-up and otherwise falls back, logging why; `/ready` reports what is in use (`status: degraded`).
- **Rate limit:** fixed 60-second window per client (`INCR` + `EXPIRE` in one pipeline). Client = socket address; `X-Forwarded-For` only when `GROUNDCHECK_TRUST_PROXY_HEADERS=true` (behind our own proxy). If the limiter errors, the request is allowed (fail open: abuse protection, not billing).
- **Daily budget:** `INCRBYFLOAT` on one key per UTC day, shared by all workers. Each paid request gets a `BudgetedClient` capped at what is left; spend is recorded even when the check fails. If the ledger cannot be read, the budget counts as spent (fail closed on money). Paid calls only when a key is set and demo mode is off.
- **Concurrency cap:** a semaphore allows `GROUNDCHECK_MAX_CONCURRENT_CHECKS` (default 2) checks at once; others wait up to 30 s, then get 503 with `Retry-After`. URL fetching happens before taking a slot.
- **Saved checks:** Postgres table `checks` (indexed columns plus the report as JSONB), random 128-bit ids, deleted after `GROUNDCHECK_CHECK_RETENTION_DAYS` (30) at start-up. Schema created with `CREATE … IF NOT EXISTS`; a migration tool comes with the first schema change. Logs carry numbers only, never user text.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Fail at start-up when Redis/Postgres are down | Safer for consistency, but the demo would be down for a cache outage |
| Sliding-window or token-bucket limiter | Smoother, but a fixed window (max 2× burst at a boundary) is enough for abuse protection and simpler to explain |
| Rate limit by API key | No accounts in the product; per-client address is the practical key |
| Alembic migrations now | One table, no changes yet: extra machinery with nothing to migrate |
| asyncio endpoints | The work is CPU-bound inference; sync endpoints in FastAPI's thread pool plus an explicit semaphore is simpler and honest about capacity |

## Consequences
- With fallbacks, two API instances could disagree (separate in-memory limits and caches) until Redis is back; `/ready` makes this visible.
- Concurrent paid requests can together overshoot the daily cap by up to one request's spend each.
- Fixed-window bursts and per-process fetch spacing are accepted limitations.
- Live tests run against real Redis and Postgres in CI (service containers).

## How I would explain this in an interview
Each external service sits behind a tiny interface with an in-memory twin, so tests need no servers and the demo degrades instead of crashing, and `/ready` tells you when it has. Rate limits fail open because they protect capacity; the budget fails closed because it protects money. A semaphore makes CPU capacity explicit: two checks at a time, then 503 instead of everyone getting slow.
