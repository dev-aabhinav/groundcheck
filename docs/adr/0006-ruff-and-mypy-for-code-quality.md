# 0006: Ruff for lint and format, mypy (strict) for type checking

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
CI must catch mistakes before review. Python is dynamically typed, so many bugs (wrong argument type, missing `None` check) only show up at runtime.

## Decision
- **Ruff** for linting and formatting (rules E, F, I, B, UP, SIM; line length 100).
- **mypy in strict mode** with the Pydantic plugin over `groundcheck/` and `api/`.
- pytest with warnings turned into errors.

## Alternatives considered
| Option | Why rejected |
|---|---|
| flake8 + isort + black | Three tools and three configs doing what Ruff does alone, much slower. |
| pyright | Equally good checker; mypy has the official Pydantic plugin and is more common in Python interviews and job descriptions. |
| No type checker | Gives up the cheapest bug-finding tool available. |

## Consequences
Every function needs type hints. Some ML libraries ship without type stubs; those imports will be marked as untyped explicitly rather than turning strict mode off.

## How I would explain this in an interview
Ruff replaces several linters and runs in milliseconds, and strict mypy makes types part of the contract between pipeline stages. CI blocks a merge on either, so style and type errors never reach review.
