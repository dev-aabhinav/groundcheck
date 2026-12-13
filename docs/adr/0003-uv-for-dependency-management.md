# 0003: uv for dependency management

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
We need reproducible installs on a laptop, in CI and in Docker: the same versions everywhere, separated runtime and dev dependencies, and a lock file.

## Decision
Use [uv](https://docs.astral.sh/uv/): dependencies declared in `pyproject.toml` (standard PEP 621 format), exact versions locked in `uv.lock`, dev tools in a `dev` dependency group. CI runs `uv sync --locked`, which fails if the lock file is stale.

## Alternatives considered
| Option | Why rejected |
|---|---|
| Poetry | Mature and capable, but slower resolves and installs, and its own metadata format historically diverged from the PEP 621 standard. uv covers the same features. |
| pip + requirements.txt | No real lock file with hashes for transitive dependencies unless we add pip-tools; no built-in dev/runtime split or Python version management. |
| conda | Heavy, and mostly useful for non-Python binaries (CUDA) that a CPU-only project does not need. |

## Consequences
Very fast installs (seconds), one tool for venv, Python version and locking. Developers must install uv (one command). uv is younger than Poetry, so we pin its minor version in the Dockerfile.

## How I would explain this in an interview
I used uv because it gives a real lock file and installs in seconds, which keeps CI and Docker builds fast. Dependencies live in the standard `pyproject.toml`, so moving to another tool later would be cheap.
