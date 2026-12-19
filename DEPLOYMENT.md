# Deployment

How GroundCheck is deployed, how to deploy it yourself, and how to turn on the live API later. Decision and prices: [ADR 0035](docs/adr/0035-zero-cost-deployment.md). Operations: [docs/RUNBOOK.md](docs/RUNBOOK.md).

## What runs where

```mermaid
flowchart LR
    subgraph GH["GitHub (push to main)"]
        CI["CI jobs<br/>lint · types · tests · live backends<br/>web build · eval smoke · image health"]
        DW["deploy-web<br/>(needs every job green)"]
        CI --> DW
    end
    DW -->|"vercel build + deploy --prod"| V["Vercel Hobby ($0)<br/>static website, no API"]
    V --> U["Visitors<br/>examples · evaluation · check page (notice)"]
    IMG["API image<br/>built + health-checked in CI<br/>not hosted (owner's choice)"] -.->|"later: 1 GB host"| API["API + Postgres + Redis"]
    API -.->|"NEXT_PUBLIC_API_URL"| V
```

| Part | Where | Cost | State |
|---|---|---|---|
| Website (`web/`) | Vercel Hobby | $0 | deployed by CI once the secrets below exist |
| API (`deploy/api.Dockerfile`) | not hosted | – | image built and health-checked on every push |
| Postgres, Redis | not hosted | – | only needed with the API |
| LLM calls | none | $0 | demo mode on; no key anywhere |

**The live site** shows:
- the examples gallery: real pipeline output on public RAGTruth answers and constructed cases;
- the evaluation dashboard: every number copied from a saved run;
- a check page that says checking is not available on this site and how to run it locally.

It never calls an API, so it cannot run up a bill.

## Deploy the website (one-time setup, about 10 minutes)

You need a free Vercel account. Vercel's Hobby plan is for personal, non-commercial use.

1. **Create a Vercel project.** In the Vercel dashboard: *Add New → Project → Import* the `groundcheck` GitHub repository.
   - Set **Root Directory** to `web`. Framework: Next.js, detected automatically.
   - Do **not** add `NEXT_PUBLIC_API_URL`.
   - Under *Settings → Git*, turn off automatic deployments, so only CI deploys (after the checks pass). Or leave them on if you prefer Vercel to deploy every push itself.
2. **Get the IDs.** On your computer, in `web/`, run:
   ```bash
   npx vercel link
   ```
   then:
   ```bash
   cat .vercel/project.json
   ```
   It holds `orgId` and `projectId`. `.vercel/` is git-ignored.
3. **Create a token.** Vercel → *Account Settings → Tokens → Create*. Scope it to your account, with an expiry date.
4. **Add three GitHub secrets.** Repository → *Settings → Secrets and variables → Actions*:

   | Secret | Value |
   |---|---|
   | `VERCEL_TOKEN` | the token from step 3 |
   | `VERCEL_ORG_ID` | `orgId` from step 2 |
   | `VERCEL_PROJECT_ID` | `projectId` from step 2 |

5. **Deploy.** Push to `main` (or re-run the latest CI run). When every check is green, the **Deploy website** job:
   - builds `web/` with the Vercel CLI and deploys it to production;
   - checks the live pages: the check page shows the notice, the examples list and the dashboard load.

   The job log prints the URL.

Until the secrets exist, **Deploy website** prints "deployment skipped" and passes. Secrets are never stored in the repository.

## Run everything locally (the full checker)

```bash
docker compose up --build            # API + Postgres + Redis on :8000
```

Then, in a second terminal:

```bash
cd web && cp .env.example .env.local && npm ci && npm run dev    # site on :3000
```

The image contains the two default models (180 MB). It needs no network after the build and about 700 MB of RAM.

## Turn on the live API later (costs money: ask first)

The image is ready. What it needs, measured in [bench/results/2026-12-19_container_footprint](bench/results/2026-12-19_container_footprint/summary.md):

| Need | Value |
|---|---|
| RAM | at least 1 GB (peak 679 MiB) |
| CPU | 1 shared CPU is enough for a demo (`MAX_CONCURRENT_CHECKS=1`) |
| Port | listens on `$PORT` (default 8000) |
| Health check | `GET /health`; readiness `GET /ready` |

Steps:
1. **Re-check prices.** The table in ADR 0035 was correct on 2026-12-19 only.
2. **Create free databases:** Postgres (for example Neon) and Redis (for example Upstash). Copy their connection URLs.
3. **Deploy the image** to a 1 GB container host (for example Fly.io: `fly launch --dockerfile deploy/api.Dockerfile`, then `fly scale memory 1024`). Set these as the host's **secrets**, not in git:
   ```
   GROUNDCHECK_ENV=prod
   GROUNDCHECK_DATABASE_URL=<postgres url>
   GROUNDCHECK_REDIS_URL=<redis url, rediss:// for TLS>
   GROUNDCHECK_CORS_ORIGINS=["https://<your-site>.vercel.app"]
   GROUNDCHECK_TRUST_PROXY_HEADERS=true     # only if the host's proxy overwrites X-Forwarded-For
   GROUNDCHECK_MAX_CONCURRENT_CHECKS=1
   GROUNDCHECK_DEMO_MODE=true               # keep: no paid LLM calls
   ```
4. **Check it.** `curl https://<api>/ready` should show `"redis": "redis"` and `"postgres": "postgres"`.
5. **Point the site at it.** In Vercel, add `NEXT_PUBLIC_API_URL=https://<api>` for Production, then re-run CI. Remove the `grep "not available on this site"` line from the deploy job's live check.

**Budget caps that stay on:**
- demo mode, so no paid LLM calls;
- `GROUNDCHECK_DAILY_BUDGET_USD` (default $1, shared across processes through Redis) if paid mode is ever enabled;
- 10 checks per client per minute;
- a concurrency cap (`MAX_CONCURRENT_CHECKS`) with a queue timeout.

## The demo GIF

`docs/demo.gif` was recorded on 2026-12-19 from a production build of the website pointed at the API image running locally. The live $0 site cannot run new checks, so the GIF shows the full checker.

It was recorded with `docs/demo-recording.js` (Playwright) and converted with ffmpeg:

```bash
node docs/demo-recording.js <video-dir>
ffmpeg -i <video>.webm -vf "fps=8,scale=880:-1,palettegen=max_colors=128" pal.png
ffmpeg -i <video>.webm -i pal.png -lavfi "fps=8,scale=880:-1[x];[x][1:v]paletteuse=dither=bayer" docs/demo.gif
```
