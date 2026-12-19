# 0020: GitHub Actions for CI/CD

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
Every push must be linted, type-checked and tested, and the Docker image must still build. Later (M9), CI runs a small evaluation smoke test and deploys.

## Decision
GitHub Actions workflow `.github/workflows/ci.yml` with two jobs: Python checks (`uv sync --locked`, ruff, ruff format, mypy, pytest) and a Docker build. Deployment and the eval smoke test are added in M9.

**Update (M9).** Jobs now: Python checks; live Redis/Postgres tests; the web app; an eval smoke test (`eval/smoke_check.py`); the API image built and health-checked offline; and `deploy-web`, which needs all of them and deploys the website to Vercel ([ADR 0035](0035-zero-cost-deployment.md)).

## Alternatives considered
| Option | Why rejected |
|---|---|
| CircleCI | Separate account and config; no advantage for a GitHub-hosted project. |
| GitLab CI | Would need mirroring the repository to GitLab. |

## Consequences
CI runs on GitHub's hosted runners with no extra accounts. Tests must stay fast and offline (mocked LLM calls), which also keeps CI free of API costs.

## How I would explain this in an interview
CI lives next to the code in GitHub Actions: lint, strict types, tests and an image build on every push, with the lock file enforced. Unit tests never touch the network, so CI is fast, deterministic and costs nothing in API fees.
