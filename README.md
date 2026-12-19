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

> **Status:** milestone M9 (deployment). The public website runs at $0 on Vercel's free plan with **no live API**: the examples gallery (real pipeline output next to human annotations) and the evaluation dashboard (every number from a saved run) work fully, and the check page says plainly that checking your own answers needs the API, which you run locally with `docker compose up` ([ADR 0035](docs/adr/0035-zero-cost-deployment.md), [DEPLOYMENT.md](DEPLOYMENT.md)). Live URL: not deployed yet (it needs the owner's Vercel account; the CI job is ready). The API image has its models baked in, starts in 2.2 s and needs about 680 MiB of RAM (measured). Locally, `POST /check` takes 0.94 s on average on real AI answers with an empty cache (CPU only). The NLI verifier is strong on FEVER-style claims and no better than the word-overlap baseline on RAGTruth; the citation check agrees with human judges about two times in three on AttributionBench. The LLM judge, cascade and LLM claim extractor are built but not measured (no paid API calls approved).

![GroundCheck checking an answer whose citations point at the wrong sources: claims highlighted by verdict, the evidence panel, suggested fixes and source cards, then the examples gallery and the evaluation dashboard](docs/demo.gif)

*Recorded from the full checker running locally (website + API image); the public $0 site shows the same reports for the pre-computed examples only.*

## Results

Verification results on the test split, with the two baselines as the floor. Values are shown with 95% bootstrap confidence intervals and are generated from `eval/results/*/run.json` by `eval/results_table.py`. Methodology, datasets, licences and limitations: [docs/EVALUATION.md](docs/EVALUATION.md).

| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy | ECE | Latency/claim (mean) | Cost/1k claims | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fever | test | majority | 2000 | 0.167 [0.159, 0.174] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.334 [0.313, 0.353] | 0.666 [0.647, 0.687] | 0.00 ms | $0.00 | [2026-12-13_fever_test_majority](eval/results/2026-12-13_fever_test_majority/summary.md) |
| fever | test | word_overlap | 2000 | 0.332 [0.316, 0.350] | 0.908 [0.878, 0.934] | 0.259 [0.235, 0.282] | 0.432 [0.410, 0.455] | 0.289 [0.268, 0.309] | 0.01 ms | $0.00 | [2026-12-13_fever_test_word_overlap](eval/results/2026-12-13_fever_test_word_overlap/summary.md) |
| ragtruth | test | majority | 2976 | 0.318 [0.316, 0.320] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.914 [0.900, 0.926] | 0.086 [0.074, 0.100] | 0.00 ms | $0.00 | [2026-12-13_ragtruth_test_majority](eval/results/2026-12-13_ragtruth_test_majority/summary.md) |
| ragtruth | test | word_overlap | 2976 | 0.333 [0.318, 0.348] | 0.156 [0.130, 0.185] | 0.514 [0.448, 0.580] | 0.703 [0.676, 0.729] | 0.111 [0.088, 0.134] | 0.08 ms | $0.00 | [2026-12-13_ragtruth_test_word_overlap](eval/results/2026-12-13_ragtruth_test_word_overlap/summary.md) |
| fever | test | nli-base | 2000 | 0.697 [0.676, 0.717] | 0.957 [0.945, 0.968] | 0.824 [0.803, 0.844] | 0.713 [0.693, 0.733] | 0.241 [0.222, 0.262] | 49.11 ms | $0.00 | [2026-12-15_fever_test_nli-base](eval/results/2026-12-15_fever_test_nli-base/summary.md) |
| fever | test | nli-small | 2000 | 0.684 [0.664, 0.706] | 0.962 [0.950, 0.973] | 0.838 [0.818, 0.859] | 0.703 [0.684, 0.725] | 0.247 [0.228, 0.268] | 23.51 ms | $0.00 | [2026-12-15_fever_test_nli-small](eval/results/2026-12-15_fever_test_nli-small/summary.md) |
| fever | test | nli-xsmall | 2000 | 0.746 [0.725, 0.764] | 0.962 [0.951, 0.972] | 0.873 [0.856, 0.893] | 0.753 [0.734, 0.773] | 0.195 [0.177, 0.214] | 23.14 ms | $0.00 | [2026-12-15_fever_test_nli-xsmall](eval/results/2026-12-15_fever_test_nli-xsmall/summary.md) |
| ragtruth | test | nli-base | 2976 | 0.335 [0.317, 0.352] | 0.155 [0.128, 0.180] | 0.603 [0.537, 0.668] | 0.660 [0.637, 0.681] | 0.339 [0.318, 0.360] | 237.22 ms | $0.00 | [2026-12-15_ragtruth_test_nli-base](eval/results/2026-12-15_ragtruth_test_nli-base/summary.md) |
| ragtruth | test | nli-small | 2976 | 0.313 [0.296, 0.333] | 0.145 [0.124, 0.168] | 0.755 [0.696, 0.811] | 0.568 [0.547, 0.590] | 0.479 [0.460, 0.500] | 192.24 ms | $0.00 | [2026-12-15_ragtruth_test_nli-small](eval/results/2026-12-15_ragtruth_test_nli-small/summary.md) |
| ragtruth | test | nli-xsmall | 2976 | 0.321 [0.299, 0.347] | 0.144 [0.123, 0.166] | 0.798 [0.747, 0.849] | 0.546 [0.523, 0.568] | 0.527 [0.506, 0.550] | 184.31 ms | $0.00 | [2026-12-15_ragtruth_test_nli-xsmall](eval/results/2026-12-15_ragtruth_test_nli-xsmall/summary.md) |
| fever | test | nli-xsmall-hybrid | 2000 | 0.746 [0.725, 0.764] | 0.962 [0.951, 0.972] | 0.872 [0.854, 0.891] | 0.753 [0.734, 0.773] | 0.194 [0.177, 0.214] | 51.00 ms | $0.00 | [2026-12-16_fever_test_nli-xsmall-hybrid](eval/results/2026-12-16_fever_test_nli-xsmall-hybrid/summary.md) |
| ragtruth | test | nli-xsmall-hybrid | 2976 | 0.347 [0.324, 0.373] | 0.162 [0.139, 0.186] | 0.763 [0.707, 0.819] | 0.614 [0.590, 0.636] | 0.452 [0.427, 0.477] | 285.24 ms | $0.00 | [2026-12-16_ragtruth_test_nli-xsmall-hybrid](eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid/summary.md) |

The default verifier is `nli-xsmall` ([ADR 0027](docs/adr/0027-default-verifier-and-cascade.md)): DeBERTa-v3 xsmall NLI, int8, reading the top 5 evidence sentences together. It more than doubles macro-F1 on FEVER but does not beat word overlap on RAGTruth, where it flags 45% of correct sentences. M8 error analysis found that joining five passages sometimes hides a passage that supports the claim on its own; an opt-in `nli-xsmall-hybrid` mode fixes that and lifts RAGTruth test macro-F1 from 0.321 to 0.347 (paired gain +0.026 [+0.021, +0.031]), at about twice the time per claim and with flag recall down from 0.798 to 0.763. It missed the latency limit set before testing, so it is not the default ([ADR 0034](docs/adr/0034-evidence-reading-after-error-analysis.md)). "Flag" treats *contradicted* or *not enough info* as the positive class. On RAGTruth, always answering "supported" gets 0.914 accuracy but catches no problems, which is why macro-F1 and flag recall are the headline metrics. Hardware: Intel Xeon @ 2.30GHz, 4 logical CPUs.

**Claim extraction** (hand-labelled set of 18 answers, test split; see [docs/EVALUATION.md](docs/EVALUATION.md#claim-extraction-m2) and [ADR 0023](docs/adr/0023-claim-extraction-evaluation.md)):

| Split | Extractor | Answers | Gold claims | Predicted claims | Claim recall | Claim precision | Gold claims per matched prediction | Check-worthy precision | Check-worthy recall | Cost | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| test | rule_based | 12 | 190 | 87 | 0.689 [0.557, 0.796] | 0.667 [0.569, 0.767] | 2.259 [1.965, 2.619] | 0.897 [0.830, 0.961] | 1.000 [1.000, 1.000] | $0.0000 | [2026-12-13_extraction_test_rule_based](eval/results/2026-12-13_extraction_test_rule_based/summary.md) |

The rule-based baseline picks the right sentences but keeps about two facts per claim and leaves pronouns unresolved. LLM extractor: not measured yet.

**Retrieval** (FEVER claims against their Wikipedia pages plus 4 random pages, test split; see [docs/EVALUATION.md](docs/EVALUATION.md#retrieval-m3) and [ADR 0026](docs/adr/0026-default-retrieval-configuration.md)):

| Split | Ranker | Queries | Hit@1 | Hit@5 | Hit@10 | Evidence recall@5 | MRR@10 | Latency/request (mean, p95) | Run |
|---|---|---|---|---|---|---|---|---|---|
| test | bm25 | 1332 | 0.701 [0.676, 0.726] | 0.930 [0.915, 0.944] | 0.975 [0.967, 0.984] | 0.898 [0.883, 0.913] | 0.798 [0.779, 0.816] | 2 / 3 ms | [2026-12-13_retrieval_test_bm25](eval/results/2026-12-13_retrieval_test_bm25/summary.md) |
| test | bm25-rerank | 1332 | 0.806 [0.784, 0.828] | 0.965 [0.956, 0.974] | 0.993 [0.989, 0.997] | 0.931 [0.919, 0.943] | 0.877 [0.862, 0.891] | 125 / 195 ms | [2026-12-13_retrieval_test_bm25-rerank](eval/results/2026-12-13_retrieval_test_bm25-rerank/summary.md) |
| test | dense-bge | 1332 | 0.665 [0.640, 0.691] | 0.947 [0.934, 0.959] | 0.987 [0.980, 0.993] | 0.909 [0.895, 0.922] | 0.785 [0.767, 0.802] | 408 / 658 ms | [2026-12-13_retrieval_test_dense-bge](eval/results/2026-12-13_retrieval_test_dense-bge/summary.md) |
| test | dense-bge-instruct | 1332 | 0.729 [0.706, 0.754] | 0.955 [0.944, 0.966] | 0.991 [0.986, 0.995] | 0.921 [0.908, 0.934] | 0.827 [0.812, 0.844] | 402 / 642 ms | [2026-12-13_retrieval_test_dense-bge-instruct](eval/results/2026-12-13_retrieval_test_dense-bge-instruct/summary.md) |
| test | dense-minilm | 1332 | 0.655 [0.630, 0.679] | 0.938 [0.926, 0.951] | 0.992 [0.988, 0.997] | 0.899 [0.885, 0.914] | 0.777 [0.761, 0.794] | 219 / 358 ms | [2026-12-13_retrieval_test_dense-minilm](eval/results/2026-12-13_retrieval_test_dense-minilm/summary.md) |
| test | hybrid | 1332 | 0.724 [0.700, 0.749] | 0.947 [0.935, 0.960] | 0.988 [0.982, 0.993] | 0.918 [0.904, 0.932] | 0.820 [0.803, 0.836] | 387 / 614 ms | [2026-12-13_retrieval_test_hybrid](eval/results/2026-12-13_retrieval_test_hybrid/summary.md) |
| test | hybrid-rerank | 1332 | 0.807 [0.785, 0.828] | 0.967 [0.957, 0.976] | 0.995 [0.991, 0.998] | 0.933 [0.922, 0.945] | 0.878 [0.863, 0.892] | 577 / 868 ms | [2026-12-13_retrieval_test_hybrid-rerank](eval/results/2026-12-13_retrieval_test_hybrid-rerank/summary.md) |

The default is `bm25-rerank`: tied with `hybrid-rerank` on hit@5 (paired difference +0.002 [+0.000, +0.004]) at under a quarter of the latency. FEVER claims reuse their evidence's words, which favours keyword search; retrieval on real AI answers is not measured yet.

**Citation check** (AttributionBench: does the text cited for a claim support it? Macro-F1 with 95% CI; see [docs/EVALUATION.md](docs/EVALUATION.md#citation-check-m5) and [ADR 0028](docs/adr/0028-citation-check.md)):

| Verifier | test (1,610) | test_ood (1,686) | Estimated citation precision, test (human: 0.500) | Latency per citation |
|---|---|---|---|---|
| word overlap | 0.636 [0.608, 0.663] | 0.788 [0.763, 0.811] | 0.648 | 0.1 ms |
| nli-xsmall (default) | 0.668 [0.640, 0.695] | 0.752 [0.729, 0.774] | 0.377 | 118 ms |
| nli-base | 0.654 [0.624, 0.682] | 0.760 [0.738, 0.783] | 0.571 | 168 ms |

The default under-estimates how many citations hold up, so the product reports citation precision as an estimate. Runs: `eval/results/2026-12-16_citation_*`.

**Source credibility** (site-type rules on 60 real URLs labelled by hand, test, run once; see [docs/CREDIBILITY.md](docs/CREDIBILITY.md)): accuracy 0.783 [0.683, 0.883]; when the rules name a type they matched the label 14 times out of 14, but they named one for only 23% of URLs ([run](eval/results/2026-12-16_credibility_test/summary.md)). The score describes the *kind* of source, never whether a publisher is right.

**API latency** (`POST /check` in-process on 30 real RAGTruth QA answers, 5.1 claims × 3 sources on average, CPU only; [run](bench/results/2026-12-16_api_latency/summary.md)): mean 0.94 s, p95 2.18 s with an empty cache; 0.01 s when cached.

## How it works

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for components, pipeline stages and data models, and [docs/adr/](docs/adr/README.md) for every design decision with the alternatives considered.

```mermaid
flowchart LR
    A[AI answer] --> B[Claims]
    S[Sources] --> P[Passages]
    B --> R[Evidence retrieval]
    P --> R
    R --> V["Verifier: NLI<br/>(LLM judge if unsure, opt-in)"]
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
curl -s -X POST http://localhost:8000/check -H 'content-type: application/json' \
  -d '{"answer": "The Eiffel Tower is in Paris. [1]", "sources": [{"text": "The Eiffel Tower is a wrought-iron lattice tower in Paris, France."}]}'
```

Web app (needs Node.js 22; the API above on port 8000):

```bash
cd web
npm ci
cp .env.example .env.local   # points the site at the local API
npm run dev                  # http://localhost:3000 (examples and evaluation pages work without the API)
```

API reference: [docs/API.md](docs/API.md) · design and capacity: [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) · operations: [docs/RUNBOOK.md](docs/RUNBOOK.md).

Evaluation (downloads ~130 MB of pinned, checksum-verified data into `data/raw/`):

```bash
uv run python eval/prepare_data.py                                    # download + verify data
uv run python eval/run_eval.py --dataset fever --split dev --verifier word_overlap
uv run python eval/run_eval.py --dataset fever --split dev --verifier nli   # downloads ~180 MB of pinned models once
uv run python eval/results_table.py                                   # table of all recorded runs
```

Checks run in CI on every push: `ruff check`, `ruff format --check`, `mypy` (strict), `pytest`, live Redis/Postgres tests, the web app (generated types current, `tsc`, Vitest, production build), an **eval smoke test** (the default verifier must reproduce the saved RAGTruth dev predictions on 40 claims), and the API image (built with models, started with no network, `/health`, `/ready` and one real `/check`). When all pass on `main`, the website is deployed to Vercel and the live pages are checked ([DEPLOYMENT.md](DEPLOYMENT.md)).

## Repository map

| Path | What it holds |
|---|---|
| `groundcheck/` | Core library: data models, settings, text utilities, verifiers, evaluation harness |
| `api/` | FastAPI application |
| `tests/` | Unit tests |
| `eval/` | Evaluation scripts, frozen split manifests, tuned configs, versioned results, and the scripts that build the web app's dashboard and gallery data |
| `bench/` | Latency benchmarks with saved results |
| `web/` | Next.js frontend: check page, examples gallery, evaluation dashboard ([web/README.md](web/README.md)) |
| `deploy/` | API Dockerfile (models baked in at build time by `api/prefetch_models.py`) |
| `DEPLOYMENT.md` | How the site is deployed, the Vercel setup, and how to host the API later |
| `docs/` | Architecture, system design, API, runbook, evaluation, credibility, ADRs |

## Limitations

See the limitations section of [docs/EVALUATION.md](docs/EVALUATION.md). Known by design: GroundCheck can only judge against the sources it is given; credibility scores describe the *kind* of source, not whether a publisher is right.

## Licence

MIT, see [LICENSE](LICENSE).
