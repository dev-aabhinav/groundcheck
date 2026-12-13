# GroundCheck

**A grounding and citation checker for AI-generated answers.**

AI search answers have repeated claims from joke posts and satire sites as if they were facts, and often credit their sources poorly. GroundCheck takes an AI answer and its sources and checks, claim by claim, whether the sources actually support what the answer says:

- splits the answer into atomic claims, each linked to its sentence;
- retrieves the best evidence passages for each claim (BM25 + embeddings + re-ranking);
- labels each claim **Supported / Contradicted / Not enough info**, with a confidence and the exact quote;
- checks whether the *cited* source is the one that supports the claim;
- scores how credible each source is, from explainable signals (e.g. satire site vs. official source);
- measures all of this on public, human-labelled datasets.

GroundCheck checks whether claims are supported by the given sources. It does not decide what is true.

> **Status:** milestone M0 (project setup and design decisions). Nothing is measured yet, so there are no results to report. The live demo, results table and demo GIF will appear here as later milestones land.

## Results

Not measured yet. Every number that appears here will link to its raw results in `eval/results/` or `bench/results/`.

## How it works

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for components, pipeline stages and data models, and [docs/adr/](docs/adr/README.md) for every design decision with the alternatives considered.

```mermaid
flowchart LR
    A[AI answer] --> B[Claims]
    S[Sources] --> P[Passages]
    B --> R[Evidence retrieval]
    P --> R
    R --> V[Verifier: NLI, then LLM judge if unsure]
    V --> C[Citation check]
    S --> K[Source credibility]
    C --> O[Report]
    K --> O
```

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/) and Python 3.11+ for local development, or Docker for the full stack.

```bash
uv sync                      # install dependencies (incl. dev tools)
uv run pytest                # run tests
uv run uvicorn api.main:app --reload   # API on http://localhost:8000 (docs at /docs)
```

With Docker Compose (API + Postgres + Redis):

```bash
cp .env.example .env         # optional; safe defaults are used without it
docker compose up --build
curl http://localhost:8000/health
```

Checks run in CI on every push: `ruff check`, `ruff format --check`, `mypy` (strict), `pytest`, and a Docker image build.

## Repository map

| Path | What it holds |
|---|---|
| `groundcheck/` | Core library: data models, settings, pipeline stages |
| `api/` | FastAPI application |
| `tests/` | Unit tests |
| `eval/` | Evaluation harness and versioned results *(M1)* |
| `bench/` | Latency and cost benchmarks *(M4/M6)* |
| `web/` | Next.js frontend *(M7)* |
| `deploy/` | Dockerfiles and deployment config |
| `docs/` | Architecture, ADRs and other docs |

## Limitations

Not measured yet. Known by design: GroundCheck can only judge against the sources it is given; credibility scores describe the *kind* of source, not whether a publisher is right.

## Licence

MIT, see [LICENSE](LICENSE).
