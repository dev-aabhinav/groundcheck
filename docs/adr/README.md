# Architecture Decision Records

One file per significant decision. Template: [0000-template.md](0000-template.md).

| ADR | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions as ADRs | accepted |
| [0002](0002-python-for-backend-and-ml.md) | Python 3.11+ for the backend and ML code | accepted |
| [0003](0003-uv-for-dependency-management.md) | uv for dependency management | accepted |
| [0004](0004-fastapi-for-the-http-api.md) | FastAPI for the HTTP API | accepted |
| [0005](0005-monorepo-layout.md) | One repository with library, API, web, eval and deploy folders | accepted |
| [0006](0006-ruff-and-mypy-for-code-quality.md) | Ruff for lint and format, mypy (strict) for type checking | accepted |
| [0007](0007-three-label-verdict-scheme.md) | Three verdict labels: Supported, Contradicted, Not enough info | accepted |
| [0008](0008-claim-extraction.md) | Claim extraction with an LLM, plus a rule-based splitter as fallback and baseline | accepted (model choice depends on ADR 0013) |
| [0009](0009-bm25s-for-keyword-search.md) | BM25 keyword search with bm25s | accepted |
| [0010](0010-sentence-transformers-embeddings.md) | Open sentence-transformers model for embeddings | accepted; runs on ONNX Runtime (0025); bge-small-en-v1.5 chosen (0026) |
| [0011](0011-cross-encoder-reranking.md) | Open cross-encoder for re-ranking | accepted; kept after M3 measured a significant gain (0026) |
| [0012](0012-nli-verifier-deberta-onnx.md) | Open DeBERTa-v3 NLI model, exported to ONNX and quantized, as the first verifier | accepted; xsmall int8 chosen (0027) |
| [0013](0013-llm-judge-provider.md) | Hosted LLM for the judge and claim extractor | proposed (needs the owner's approval before any paid call) |
| [0014](0014-in-memory-vector-search.md) | In-memory exact vector search with NumPy instead of FAISS | accepted (changes the default in the original plan) |
| [0015](0015-redis-for-caching.md) | Redis for caching verifier results | accepted |
| [0016](0016-postgresql-for-persistence.md) | PostgreSQL for saved checks and eval runs | accepted |
| [0017](0017-custom-evaluation-harness.md) | Custom evaluation harness with results as versioned files | accepted |
| [0018](0018-nextjs-frontend.md) | Next.js + TypeScript + Tailwind for the web app | accepted |
| [0019](0019-hosting.md) | Hosting | superseded by 0035 |
| [0020](0020-github-actions-ci.md) | GitHub Actions for CI/CD | accepted |
| [0021](0021-evaluation-datasets-and-splits.md) | FEVER (gold evidence) and RAGTruth as evaluation datasets, with frozen manifests | accepted |
| [0022](0022-metrics-and-confidence-intervals.md) | Macro-F1 and flag precision/recall as headline metrics, with group bootstrap intervals | accepted |
| [0023](0023-claim-extraction-evaluation.md) | Evaluate claim extraction on a small hand-labelled set with word-overlap matching | accepted |
| [0024](0024-retrieval-benchmark.md) | Evaluate retrieval on FEVER claims against their gold pages plus distractor pages | accepted |
| [0025](0025-onnx-runtime-instead-of-pytorch.md) | Run embedding and cross-encoder models with ONNX Runtime, not PyTorch | accepted |
| [0026](0026-default-retrieval-configuration.md) | Default retrieval is BM25 with cross-encoder re-ranking, top 5 passages per claim | accepted |
| [0027](0027-default-verifier-and-cascade.md) | Default verifier is DeBERTa-v3 xsmall NLI (int8, passages read together); the LLM cascade stays off until measured | accepted |
| [0028](0028-citation-check.md) | Check each cited source on its own with the default verifier; measure on AttributionBench | accepted |
| [0029](0029-explainable-credibility-score.md) | Source credibility is an additive score from published rules, with every reason shown | accepted |
| [0030](0030-answer-report.md) | The answer report: per-source verdicts aggregated per claim, groundedness, weakest sources and rule-based fixes | accepted |
| [0031](0031-url-fetching-policy.md) | Fetch only user-supplied URLs, politely and safely, with the standard library | accepted |
| [0032](0032-api-backends-and-limits.md) | Redis and Postgres behind small interfaces with in-memory fallbacks; fixed-window rate limit, shared daily budget, concurrency cap | accepted |
| [0033](0033-web-app-structure.md) | Web app: a thin client typed from OpenAPI; dashboard and gallery from generated, tested data files | accepted |
| [0034](0034-evidence-reading-after-error-analysis.md) | After M8 error analysis the default verifier stays; "hybrid" evidence reading ships opt-in (better on RAGTruth, over the latency limit) | accepted |
| [0035](0035-zero-cost-deployment.md) | Deploy the website at $0 (Vercel Hobby) with no live API; the API image is built and health-checked in CI, ready to host | accepted |
