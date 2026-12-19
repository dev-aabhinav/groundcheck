# 0016: PostgreSQL for saved checks and eval runs

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M6: `api/backends.py`, table `checks`; fallbacks and retention in ADR 0032)

## Context
Users can share a completed check by link, and the dashboard lists evaluation runs. Both need durable storage with simple relational queries (checks → claims → verdicts).

## Decision
PostgreSQL; Postgres 16 in Docker Compose locally and a managed free tier in production (chosen in M9; in M9 the owner chose not to host the API, so production Postgres waits for that, see ADR 0035). Nested results are stored as JSONB alongside indexed columns for the fields we query.

## Alternatives considered
| Option | Why rejected |
|---|---|
| SQLite | Great locally, but a file on one container's disk does not survive redeploys on most container platforms and cannot be shared by several instances. |
| MongoDB | Our data is relational enough (runs, checks, verdicts) and Postgres JSONB covers the document-shaped parts. |

## Consequences
A managed database is needed in production. Eval results are *also* written as versioned files in `eval/results/` (ADR 0017), so the database is never the only copy of a reported number.

## How I would explain this in an interview
Postgres gives me relational queries for runs and checks and JSONB for the nested verdict data, in one database. The canonical evaluation numbers are versioned files in git, so the database serves the dashboard but is never the source of truth.
