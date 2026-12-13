# 0002: Python 3.11+ for the backend and ML code

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0

## Context
The core work is ML: NLI models, embeddings, BM25, evaluation statistics, dataset loading. The API is a thin layer over that pipeline. The project must run on a CPU-only laptop.

## Decision
Python, minimum version 3.11 (pinned to 3.12 for development and the Docker image via `.python-version`). 3.11 brings `StrEnum`, `tomllib` and faster CPython; 3.12 has broad wheel support across the ML libraries we need (onnxruntime, sentence-transformers, numpy).

## Alternatives considered
| Option | Why rejected |
|---|---|
| TypeScript end to end | ML and statistics libraries are far weaker; we would rewrite BM25, tokenisers and bootstrap code ourselves. |
| Go API + Python model server | Two languages and a network hop between them for no benefit at this scale; adds a deployment unit. |
| Python 3.13 | Supported by our code, but some ML wheels lag new Python releases; 3.12 is the safer pin today. `requires-python >=3.11` keeps the door open. |

## Consequences
One language for API, pipeline and evaluation, so the same code that is evaluated is the code that is served. Python is slower than Go for request handling, but request time is dominated by model inference, not by Python glue.

## How I would explain this in an interview
The heavy lifting is ML inference and evaluation, and Python is where those libraries live. Keeping the API in the same language means the exact pipeline I benchmark is the one I serve, with no translation layer to get out of sync.
