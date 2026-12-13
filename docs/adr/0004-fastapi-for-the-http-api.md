# 0004: FastAPI for the HTTP API

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
Other tools must call `POST /check` with a documented contract. Request and response bodies are nested structures (claims, verdicts, sources) that we already model with Pydantic.

## Decision
FastAPI served by uvicorn. Request/response models are Pydantic classes, so validation and the OpenAPI docs (`/docs`) come from the same definitions as the pipeline's data models.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Flask | No built-in request validation or OpenAPI generation; we would add marshmallow or similar and keep two schema definitions. |
| Django (+ DRF) | Built for database-backed websites; ORM, admin and templates are mostly unused weight here. |
| Node/Express | Would split the codebase across two languages (see ADR 0002). |

## Consequences
Typed, self-documenting API with little code. CPU-heavy model calls must not block the async event loop: plain `def` endpoints run in FastAPI's thread pool, and we revisit this with load tests in M6.

## How I would explain this in an interview
FastAPI lets one Pydantic model act as the validator, the documentation and the type hint. Since the whole pipeline already speaks Pydantic, the API is a thin shell over it, and `/docs` is always in sync with the code.
