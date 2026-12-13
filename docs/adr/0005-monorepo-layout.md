# 0005: One repository with library, API, web, eval and deploy folders

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
GroundCheck has a core library, an API, a web frontend, an evaluation harness, benchmarks and deployment files. They change together (a new verdict field touches the library, API and UI).

## Decision
A single repository:
- `groundcheck/` core library (pipeline stages, no web code)
- `api/` FastAPI app that imports the library
- `web/` Next.js frontend
- `eval/` evaluation harness and `eval/results/` versioned results
- `bench/` latency/cost benchmarks and `bench/results/`
- `deploy/` Dockerfiles and platform config
- `docs/` project documentation and ADRs
- `tests/` Python tests

A flat layout (`groundcheck/` at the root, not `src/groundcheck/`) because it is simpler to read; the test suite imports the installed package either way.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Separate repos for API, web and eval | Cross-cutting changes need several coordinated pull requests; versions drift. |
| `src/` layout | Protects against importing the un-installed package by accident, but uv installs the project in editable mode anyway; the extra directory level costs readability. |
| Library and API in one package | Would make the eval harness import web framework code it does not need. |

## Consequences
One clone, one CI workflow, atomic changes. The library must never import from `api/` (dependency points one way only).

## How I would explain this in an interview
It is a small monorepo: the core library knows nothing about HTTP, the API is a thin wrapper, and the evaluation harness calls the same library directly. That separation is what lets me benchmark exactly the code that production runs.
