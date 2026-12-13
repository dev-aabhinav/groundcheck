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

> **Status:** milestone M2 (claim extraction). Verification is measured for trivial baselines only; the real verifiers arrive in M4. The LLM claim extractor is built but not measured yet (no paid API calls approved). The live demo and demo GIF will appear here in M9.

## Results

Test-split results so far are **baselines only**: the floor that later methods must beat. Values are shown with 95% bootstrap confidence intervals and are generated from `eval/results/*/run.json` by `eval/results_table.py`. Methodology, datasets, licences and limitations: [docs/EVALUATION.md](docs/EVALUATION.md).

| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy | ECE | Latency/claim (mean) | Cost/1k claims | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fever | test | majority | 2000 | 0.167 [0.159, 0.174] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.334 [0.313, 0.353] | 0.666 [0.647, 0.687] | 0.00 ms | $0.00 | [2026-12-13_fever_test_majority](eval/results/2026-12-13_fever_test_majority/summary.md) |
| fever | test | word_overlap | 2000 | 0.332 [0.316, 0.350] | 0.908 [0.878, 0.934] | 0.259 [0.235, 0.282] | 0.432 [0.410, 0.455] | 0.289 [0.268, 0.309] | 0.01 ms | $0.00 | [2026-12-13_fever_test_word_overlap](eval/results/2026-12-13_fever_test_word_overlap/summary.md) |
| ragtruth | test | majority | 2976 | 0.318 [0.316, 0.320] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.914 [0.900, 0.926] | 0.086 [0.074, 0.100] | 0.00 ms | $0.00 | [2026-12-13_ragtruth_test_majority](eval/results/2026-12-13_ragtruth_test_majority/summary.md) |
| ragtruth | test | word_overlap | 2976 | 0.333 [0.318, 0.348] | 0.156 [0.130, 0.185] | 0.514 [0.448, 0.580] | 0.703 [0.676, 0.729] | 0.111 [0.088, 0.134] | 0.08 ms | $0.00 | [2026-12-13_ragtruth_test_word_overlap](eval/results/2026-12-13_ragtruth_test_word_overlap/summary.md) |

"Flag" treats *contradicted* or *not enough info* as the positive class. On RAGTruth, always answering "supported" gets 0.914 accuracy but catches no problems, which is why macro-F1 and flag recall are the headline metrics. Hardware: Intel Xeon @ 2.30GHz, 4 logical CPUs.

**Claim extraction** (hand-labelled set of 18 answers, test split; see [docs/EVALUATION.md](docs/EVALUATION.md#claim-extraction-m2) and [ADR 0023](docs/adr/0023-claim-extraction-evaluation.md)):

| Split | Extractor | Answers | Gold claims | Predicted claims | Claim recall | Claim precision | Gold claims per matched prediction | Check-worthy precision | Check-worthy recall | Cost | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| test | rule_based | 12 | 190 | 87 | 0.689 [0.557, 0.796] | 0.667 [0.569, 0.767] | 2.259 [1.965, 2.619] | 0.897 [0.830, 0.961] | 1.000 [1.000, 1.000] | $0.0000 | [2026-12-13_extraction_test_rule_based](eval/results/2026-12-13_extraction_test_rule_based/summary.md) |

The rule-based baseline picks the right sentences but keeps about two facts per claim and leaves pronouns unresolved. LLM extractor: not measured yet.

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

Evaluation (downloads ~130 MB of pinned, checksum-verified data into `data/raw/`):

```bash
uv run python eval/prepare_data.py                                    # download + verify data
uv run python eval/run_eval.py --dataset fever --split dev --verifier word_overlap
uv run python eval/results_table.py                                   # table of all recorded runs
```

Checks run in CI on every push: `ruff check`, `ruff format --check`, `mypy` (strict), `pytest`, and a Docker image build.

## Repository map

| Path | What it holds |
|---|---|
| `groundcheck/` | Core library: data models, settings, text utilities, verifiers, evaluation harness |
| `api/` | FastAPI application |
| `tests/` | Unit tests |
| `eval/` | Evaluation scripts, frozen split manifests, tuned configs and versioned results |
| `bench/` | Latency and cost benchmarks *(M4/M6)* |
| `web/` | Next.js frontend *(M7)* |
| `deploy/` | Dockerfiles and deployment config |
| `docs/` | Architecture, ADRs and other docs |

## Limitations

See the limitations section of [docs/EVALUATION.md](docs/EVALUATION.md). Known by design: GroundCheck can only judge against the sources it is given; credibility scores describe the *kind* of source, not whether a publisher is right.

## Licence

MIT, see [LICENSE](LICENSE).
