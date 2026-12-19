# 0019: Hosting

- **Status:** superseded by [ADR 0035](0035-zero-cost-deployment.md) (M9: website on Vercel at $0, API not hosted)
- **Date:** 2026-12-13
- **Milestone:** M0 (decided in M9)

## Context
The API image will contain CPU ML models (hundreds of MB of RAM at runtime). It needs Postgres and Redis. The frontend is a static/server-rendered Next.js app. Budget: free tiers wherever possible; nothing paid without the owner's approval.

## Decision (proposed)
- API: Docker container on a CPU container platform. Candidates: Fly.io, Render, Railway, Hugging Face Spaces (Docker).
- Postgres and Redis: managed free tiers.
- Frontend: Vercel.

Free-tier limits and prices change often, so they are checked when deploying (M9), recorded in this ADR's successor, and the choice is confirmed with the owner before anything that costs money.

## Alternatives considered
| Option | Why rejected |
|---|---|
| GPU hosting | Not needed: models are quantized for CPU, and GPU hosting is far more expensive. |
| Serverless functions for the API | Model loading on cold start would take seconds, and memory limits are tight for ML models. |
| A self-managed VM | Most control, but we would own OS updates, TLS and restarts. |

## Consequences
The image must stay small and start quickly; memory use is measured in M9 to pick a plan size.

## How I would explain this in an interview
The API is one Docker image with CPU models, so any container platform works. I deferred the provider choice until deployment so it was based on that month's real prices and memory measurements, not guesses.
