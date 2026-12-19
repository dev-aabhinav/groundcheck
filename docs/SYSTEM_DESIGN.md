# GroundCheck system design

How the service is put together to meet its requirements, with the trade-offs. Component details: [ARCHITECTURE.md](ARCHITECTURE.md); HTTP contract: [API.md](API.md); operations: [RUNBOOK.md](RUNBOOK.md).

## Requirements

**Functional**
- Check an AI answer against up to 5 sources (text or URLs): claims, verdicts with quotes, citation statuses, credibility per source, groundedness, weakest sources, suggested fixes.
- Share a finished check by link.

**Non-functional**
- Runs on a CPU-only machine; no GPU, no paid service by default.
- Never spends money unless explicitly enabled, and then never more than a daily cap.
- Interactive latency for a typical answer (a few seconds).
- Survives a cache or database outage (degraded, not down).
- Every reported quality number is reproducible from a saved run.
- Privacy: no user text in logs; saved checks deleted after 30 days.

## High-level design

```mermaid
flowchart LR
    U[Browser / client] -->|HTTPS| P[Hosting proxy]
    P --> A["API process (FastAPI)<br/>rate limit · fetch · semaphore"]
    A --> L["groundcheck library<br/>claims → per-source NLI → report"]
    L --> M[("ONNX models<br/>loaded once per process")]
    A <--> R[("Redis<br/>verdict cache · rate counters · daily spend")]
    A <--> D[("Postgres<br/>saved checks (JSONB)")]
    A -. "fetch user URLs<br/>robots.txt, public hosts" .-> W[Web pages]
    L -. "paid mode only,<br/>capped" .-> X[LLM API]
```

## Request path and where time goes

1. **Rate limit** (one Redis round trip).
2. **Fetch URLs** in parallel, before taking a CPU slot (I/O does not hold up the models).
3. **Take a CPU slot** (semaphore, default 2; wait ≤ 30 s, else 503).
4. **Extract claims** (rules: microseconds).
5. **Verify** each claim against each source: evidence selection (BM25 + cross-encoder re-rank) and NLI. This is almost all the time.
6. **Credibility, report, save** (milliseconds).

Measured (`bench/results/2026-12-16_api_latency/`, 30 RAGTruth QA answers, in-process, Intel Xeon 2.30 GHz × 4): 5.1 claims and 15.3 verifications per request; 61.7 ms per verification; **mean 0.94 s, p95 2.18 s cold; 0.01 s warm.** Model load and warm-up 1.7 s with models already on disk.

## Capacity (estimates from the benchmark, not measured under load)

| Quantity | Estimate | Basis |
|---|---|---|
| Model calls per check | claims × sources ≤ 15 × 5 = 75 (worst), ≈ 15 typical | limits; benchmark mean |
| Worst-case check time | ≈ 75 × 62 ms ≈ 4.6 s | ms per verification from the benchmark |
| Checks per second per instance | ≤ 2 / 0.94 s ≈ 2 at best with 2 slots | assumes the two slots do not slow each other, which is **not measured yet** (ONNX Runtime also uses several threads per call) |
| Redis memory per cached verdict | a few hundred bytes (key + small JSON) | size of `VerifierResult` JSON |

Scaling path, in order: more cache hits (popular answers and the example gallery); more instances behind the proxy (stateless; Redis/Postgres shared); smaller or distilled models; a GPU only if all else fails.

## Key decisions

| Decision | Why | Trade-off | ADR |
|---|---|---|---|
| One verification per (claim, source), reused three ways | needed to judge citations; avoids a second joint pass | a claim needing two sources together is missed | 0030 |
| Sync endpoints + explicit semaphore | CPU-bound work; makes capacity visible | requests queue, then 503 | 0032 |
| Verdict cache keyed by verifier name, version, params and text | expensive unit of work; safe across model upgrades | memory in Redis; 7-day TTL | 0015 |
| In-memory fallbacks for Redis/Postgres | demo stays up | instances may disagree while degraded | 0032 |
| Rate limit fails open, budget fails closed | capacity vs money | a broken limiter lets traffic through | 0032 |
| Fixed-window rate limit per client address | simple, one Redis op | 2× burst at a window edge | 0032 |
| Only user-supplied URLs, robots.txt, public hosts | brief's rules; SSRF safety | JS-only pages unreadable | 0031 |
| Report as JSONB plus a few columns | nested data, simple queries | schema evolution via app code | 0016 |
| Rules for fixes and credibility | traceable and free | less fluent than an LLM | 0029, 0030 |

## Failure modes

| Failure | What happens | Visible where |
|---|---|---|
| Redis down at start | in-memory cache, limits and spend (per process) | `/ready` → `degraded`, log warning |
| Redis fails mid-request | cache errors ignored; limiter allows; spend unreadable → paid calls off | logs |
| Postgres down at start / save fails | checks kept in memory / not saved (`id: null`) | `/ready`, response |
| URL unreadable | source reported with `fetch_error`; fix suggests pasting text | report |
| LLM error or budget spent | rules / NLI used instead; spend still recorded | `meta.notes`, `/ready` spend |
| Too many concurrent checks | wait up to 30 s, then 503 | client, logs |
| Model files missing | downloaded on first use (pinned revisions); first request slow | `/ready` latency |

## Security and privacy

- Secrets only from environment variables; `.env` is git-ignored.
- SSRF: public-host check on every URL and redirect; size, time and type limits.
- Input limits bound the work per request (answer, sources, claims).
- CORS limited to configured origins; only `GET` and `POST`.
- Logs: ids and counts only. Saved checks: answer and report, no full source texts, 30-day retention, unguessable ids.
- `X-Forwarded-For` trusted only behind our own proxy, so the rate limit cannot be dodged with a fake header.

## What is not built yet

Memory per process is now measured: about 680 MiB peak for the API container over 30 real checks (`bench/results/2026-12-19_container_footprint`). The API is not hosted (ADR 0035), so there is no production TLS, alerting or load test for it. Throughput under concurrent load is not measured yet.
