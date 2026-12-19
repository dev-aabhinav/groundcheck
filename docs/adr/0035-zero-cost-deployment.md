# 0035: Deploy the website at $0 with no live API; keep the API image ready to deploy

- **Status:** accepted (owner's decision, 2026-12-19)
- **Date:** 2026-12-19
- **Milestone:** M9 (resolves [ADR 0019](0019-hosting.md))

## Context
[ADR 0019](0019-hosting.md) left the choice of host open until real memory numbers and that month's prices were known.

Measured on the production image ([bench/results/2026-12-19_container_footprint](../bench/results/2026-12-19_container_footprint/summary.md)):

| Measure | Value |
|---|---|
| Image | 910 MB uncompressed, with both default models baked in |
| Time to `/ready` | 2.2 s |
| Memory after start | 665 MiB |
| Peak memory over 30 real checks | 679 MiB |

Resident memory measured inside the container (`RssAnon`) is about 660 MiB, so this is not page cache. Almost all of it is the NLI model once ONNX Runtime has optimised its graph. Turning graph optimisation off saves about 240 MiB but changes the model's scores slightly, so every saved evaluation number would stop describing production. It was rejected.

Prices checked on 2026-12-19. These come from providers' pages and recent third-party summaries, and they change often:

| Option | Fits 680 MiB? | Cost |
|---|---|---|
| Render free web service | no (512 MB) | $0; sleeps after 15 min; free Postgres expires after 30 days |
| Fly.io shared-cpu-1x, 1 GB | yes | about $6.70/month if always on, billed per second |
| Hugging Face Space, CPU Basic (2 vCPU, 16 GB) | yes | hardware free, but HF's docs say creating a Docker Space may need a paid plan ($9/month); sleeps after about 2 days idle |
| Neon Postgres free / Upstash Redis free | – | $0 (1 GB storage per project; 500K commands a month) |
| Vercel Hobby (website) | – | $0, personal non-commercial use only |

## Decision
The owner chose **no live API, at $0**.
- **Website:** deployed to Vercel Hobby as a production build with no `NEXT_PUBLIC_API_URL`.
  - Static and pre-generated pages work fully: the examples gallery (real pipeline output) and the evaluation dashboard.
  - The check page says up front that checking is not available on this site and points to the examples and to `docker compose up`. Its submit button is disabled; share links say the same. Nobody meets a connection error.
- **API:** stays a finished, tested image that is not hosted.
  - CI builds it with the models baked in, starts it with no network at all, and checks `/health`, `/ready` and one real `/check`.
  - [DEPLOYMENT.md](../DEPLOYMENT.md) gives the exact steps for a 1 GB host plus free Postgres and Redis, for when hosting it is approved.
- **Continuous deployment:** the CI job `deploy-web` deploys only from `main`, and only after every other job passed, including the new eval smoke test. It then checks the live pages. Until the repository has the Vercel secrets it reports "skipped".
- **Budget caps:**
  - The $0 site makes no API or LLM calls at all.
  - The API keeps its own caps for when it is deployed: demo mode on by default, a daily LLM budget shared through Redis, a per-client rate limit and a concurrency cap.

## Alternatives considered
| Option | Why not chosen |
|---|---|
| Fly.io 1 GB API | Recommended as the cheapest standard fit, but costs money; the owner chose $0. |
| Hugging Face Space | Free hardware, but may need a paid plan to create, and is less standard for an API. |
| Shrink the API to 512 MB | Only by changing model behaviour (see above), which would invalidate every saved evaluation number. |
| Hide the check page | Visitors should see what the tool takes as input, and why it is off here. |

## Consequences
- **What the live site shows.** It shows results computed in advance, not checks on visitors' own input. The README and the site say this plainly.
- **Turning the API on later** is a configuration change, not a code change:
  - deploy the image;
  - set `NEXT_PUBLIC_API_URL` and `GROUNDCHECK_CORS_ORIGINS`;
  - redeploy the website.
- **Re-checking prices.** Prices and free tiers above must be checked again at that point.

## How I would explain this in an interview
I measured the container before choosing a host. It needs about 680 MiB, which rules out 512 MB free tiers. I could have squeezed it by turning off ONNX graph optimisation, but that changes the model's outputs and would have broken the link between my published numbers and what runs. So the cheapest honest option was a 1 GB host at about $7 a month. The owner chose $0. The website therefore ships with the gallery and the dashboard, the check page says clearly that it is off, and the API image is built and health-checked in CI so turning it on is a config change.
