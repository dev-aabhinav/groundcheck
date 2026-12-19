# GroundCheck architecture

Version 2 (M1: evaluation harness added). Parts marked *(planned, Mx)* are designed but not built yet; this document is updated at each milestone.

## The idea in one picture

GroundCheck works like a newspaper fact-checking desk:

| Desk | GroundCheck |
|---|---|
| A reporter's draft | The AI-generated answer |
| Statements underlined in red pen | Claims (atomic facts) |
| The researcher pulling pages from the archive | Evidence retrieval |
| The fact-checker: "backs it up / says the opposite / doesn't mention it" | NLI verifier |
| The senior editor called in for hard cases | LLM judge (cascade) |
| The desk's notes on which archives are reliable or satire | Source credibility |
| The editor-in-chief testing fact-checkers on old drafts with known answers | Evaluation harness |

GroundCheck checks whether claims are **supported by the given sources**. It does not decide what is true.

## Components

```mermaid
flowchart LR
    subgraph Client
        WEB["web/ (Next.js) *planned M7*"]
        EXT["Browser extension *optional M10*"]
        TOOLS["Other tools"]
    end
    subgraph Server
        API["api/ (FastAPI)"]
        LIB["groundcheck/ core library"]
    end
    subgraph Storage
        REDIS[("Redis: verdict cache, rate limits *M6*")]
        PG[("PostgreSQL: saved checks, eval runs *M6*")]
    end
    LLM["Hosted LLM API *M2/M4, paid, capped*"]
    EVAL["eval/ scripts + groundcheck.evaluation"] --> LIB
    WEB --> API
    EXT --> API
    TOOLS --> API
    API --> LIB
    API --> REDIS
    API --> PG
    LIB --> LLM
```

Rules:
- `groundcheck/` (library) never imports from `api/`. The API and the evaluation harness both call the same library code, so what is evaluated is what is served.
- Only the library talks to the LLM, always through one client interface that enforces the budget and can be replaced by a fake in tests.

## Pipeline stages

```mermaid
flowchart TD
    A["Answer text + sources (URLs or text)"] --> B["1. Claim extraction *M2*<br/>answer → atomic claims with spans"]
    A --> C["2. Source loading and chunking *M3*<br/>sources → passages"]
    B --> D["3. Retrieval *M3*<br/>BM25 + embeddings → fuse → cross-encoder re-rank"]
    C --> D
    D --> E["4. Verification *M4*<br/>NLI → (if unsure) LLM judge"]
    E --> F["5. Citation check *M5*<br/>does the *cited* source support the claim?"]
    C --> G["6. Source credibility *M5*<br/>explainable signals per source"]
    F --> H["7. Answer report *M5/M6*<br/>groundedness, flagged claims, weakest sources, fixes"]
    G --> H
```

| Stage | Input | Output | Default method (ADR) |
|---|---|---|---|
| Claim extraction | answer text | `Claim` list with `source_span` | LLM, rule-based fallback ([0008](adr/0008-claim-extraction.md)) |
| Chunking | `Source` | `Passage` list with spans | one sentence per passage, title used for searching ([0024](adr/0024-retrieval-benchmark.md)) |
| Retrieval | claim, passages | top-5 passages | BM25 top 20 → cross-encoder re-rank; hybrid with embeddings available ([0026](adr/0026-default-retrieval-configuration.md), [0009](adr/0009-bm25s-for-keyword-search.md), [0010](adr/0010-sentence-transformers-embeddings.md), [0011](adr/0011-cross-encoder-reranking.md), [0014](adr/0014-in-memory-vector-search.md)) |
| Verification | claim, top-5 passages | `Verdict` (`VerifierResult` inside the library) | NLI (DeBERTa-v3 xsmall int8, passages read together); LLM judge cascade only with key + approval ([0027](adr/0027-default-verifier-and-cascade.md), [0012](adr/0012-nli-verifier-deberta-onnx.md), [0013](adr/0013-llm-judge-provider.md)) |
| Citation check | claims with cited ids, sources | status per claim, citation precision/recall | each claim verified against each source alone with the default verifier ([0028](adr/0028-citation-check.md)) |
| Answer report | verdicts, statuses, credibility | groundedness, weakest sources, fixes, disclaimers | rules over per-source verdicts ([0030](adr/0030-answer-report.md)) |
| Credibility | source URL, text, citation results | score 0–100, level, reasons, disclaimer | additive points from site-type rules, satire list, text signals, agreement ([0029](adr/0029-explainable-credibility-score.md), [CREDIBILITY.md](CREDIBILITY.md)) |

## Data models

Defined in `groundcheck/schemas.py` (Pydantic, immutable):

```mermaid
classDiagram
    class Span {
        +int start
        +int end
        +slice(text) str
    }
    class Claim {
        +str id
        +str text
        +Span source_span
        +tuple cited_source_ids
    }
    class Source {
        +str id
        +str text
        +str url
        +str title
    }
    class Passage {
        +str id
        +str source_id
        +str text
        +Span span
    }
    class Verdict {
        +str claim_id
        +Label label
        +float confidence
        +str evidence_passage_id
        +str evidence_quote
        +str verifier
    }
    class Label {
        <<enumeration>>
        supported
        contradicted
        not_enough_info
    }
    Claim --> Span
    Passage --> Span
    Passage --> Source : source_id
    Verdict --> Claim : claim_id
    Verdict --> Passage : evidence_passage_id
    Verdict --> Label
```

Spans are half-open `[start, end)` character offsets, like Python slices. Every claim keeps a span into the original answer so the UI can highlight the exact sentence even when the claim text was rewritten.

## Evaluation harness (M1)

Library code lives in `groundcheck/evaluation/` (importable, typed, unit-tested); thin command-line scripts live in `eval/`, next to the committed manifests (`eval/splits/`), tuned settings (`eval/configs/`) and run records (`eval/results/`).

| Module | Role |
|---|---|
| `groundcheck/evaluation/sources.py` | Pinned raw files (revision + SHA-256), download and verification |
| `groundcheck/evaluation/datasets/{fever,ragtruth}.py` | Label mapping, manifest builders, loaders → `EvalExample` |
| `groundcheck/evaluation/splits.py` | Stratified seeded sampling, JSONL manifests |
| `groundcheck/evaluation/metrics.py` | Per-label P/R/F1, macro-F1, flag P/R, ECE, reliability bins |
| `groundcheck/evaluation/bootstrap.py` | Group bootstrap confidence intervals |
| `groundcheck/evaluation/runner.py` | Times each `verify` call, computes metrics, writes the run folder |
| `groundcheck/verifiers/base.py` | `Verifier` protocol and `VerifierResult` (shared by every verifier) |
| `groundcheck/verifiers/{majority,word_overlap}.py` | Baselines (real verifiers: see Verification (M4)) |
| `groundcheck/text.py` | Rule-based sentence splitter and tokenizer |

Diagrams of the data flow and of an eval run are in [EVALUATION.md](EVALUATION.md).

## Claim extraction (M2)

```mermaid
flowchart TD
    A[answer text] --> U["sentence_units()<br/>split sentences, attach [n] markers<br/>to the sentence before them"]
    U --> F{make_extractor}
    F -->|"no key or demo mode"| R["RuleBasedExtractor<br/>one claim per claim-like sentence"]
    F -->|"key set, demo off"| L["LLMClaimExtractor<br/>numbered sentences → JSON"]
    L -->|"API error, refusal, bad JSON"| R
    L --> V["validate items<br/>drop bad sentence numbers"]
    V --> C["Claim(text, span of its sentence, cited ids)"]
    R --> C
```

| Module | Role |
|---|---|
| `groundcheck/claims/citations.py` | Finds `[1]`, `[2, 3]` markers; strips them from claim text |
| `groundcheck/claims/base.py` | `sentence_units()`, `ExtractionResult`, `ClaimExtractor` protocol |
| `groundcheck/claims/rule_based.py` | Baseline and fallback: each claim-like sentence is one claim |
| `groundcheck/claims/llm_extractor.py` | Prompt, JSON schema, validation, fallback to rules |
| `groundcheck/claims/factory.py` | Picks the extractor from settings; never spends money by default |
| `groundcheck/llm/base.py` | `LLMClient` protocol, `LLMResponse`, `LLMError` (carries cost already spent) |
| `groundcheck/llm/anthropic_client.py` | Structured-output client (JSON schema), token-based cost |
| `groundcheck/llm/pricing.py` | Dated price table; unknown models are refused |
| `groundcheck/evaluation/extraction.py` | Scores extractors against the gold set (ADR 0023) |

The model never gives character offsets: it names a sentence number and the span comes from our own splitter, so highlights can never point at text that is not in the answer.

## Retrieval (M3)

```mermaid
flowchart LR
    S[sources] --> C["chunk_sources<br/>one sentence per passage, exact spans"]
    C --> T["index_text<br/>title + passage"]
    Q[claims of one answer] --> R{Ranker}
    T --> R
    R --> B["BM25<br/>(bm25s, per-request index)"]
    R --> D["dense<br/>(ONNX bi-encoder + NumPy)"]
    B --> H["hybrid<br/>RRF, k = 60"]
    D --> H
    H --> X["cross-encoder<br/>re-ranks top 20"]
    X --> K[top-k passages per claim]
```

| Module | Role |
|---|---|
| `groundcheck/retrieval/chunking.py` | Sources → sentence passages with exact spans; title added for searching only |
| `groundcheck/retrieval/base.py` | `Ranker` protocol (ranks plain strings), `retrieve()` maps hits back to passages |
| `groundcheck/retrieval/bm25.py` | Keyword ranking with `bm25s`, using the shared tokenizer and stopwords |
| `groundcheck/retrieval/models.py` | Pinned ONNX models run with ONNX Runtime on CPU (ADR 0025) |
| `groundcheck/retrieval/dense.py` | Embedding ranking: one matrix product, exact (ADR 0014) |
| `groundcheck/retrieval/hybrid.py` | Reciprocal Rank Fusion of several rankers |
| `groundcheck/retrieval/rerank.py` | Two-stage: first-stage candidates re-scored by a cross-encoder |
| `groundcheck/evaluation/datasets/fever_retrieval.py` | Benchmark: FEVER claims vs gold pages + 4 distractor pages (ADR 0024) |
| `groundcheck/evaluation/retrieval.py` | hit@k, evidence recall@k, MRR@10, latency per request |

All claims of one answer are ranked in one call, so the BM25 index and passage embeddings are built once per request. **Default (ADR 0026): BM25 picks 20 candidates per claim, the cross-encoder re-orders them, and the top 5 go to the verifier.** Hybrid + re-rank was tied with it on dev and test hit@5 but about 4.5× slower; it stays available through `groundcheck/retrieval/factory.py`.

## Verification (M4)

Each claim is checked against the passages the evidence selector picks for it. Verifiers share one interface (`Verifier.verify(claim, evidence) -> VerifierResult`), so the evaluation harness, the cascade and the API treat them alike.

```mermaid
flowchart LR
    C[claim] --> S["EvidenceSelector<br/>sentence passages → top 5<br/>(bm25-rerank, ADR 0026)"]
    E[evidence texts] --> S
    S --> N["NLI verifier<br/>DeBERTa-v3 xsmall int8, ONNX<br/>passages joined, 1 call"]
    N --> D{"P(entail) ≥ 0.05?<br/>P(contra) ≥ 0.95?"}
    D --> V[verdict + confidence + quote]
    N -. "cascade, only with key + approval<br/>confidence < 0.85" .-> J["LLM judge<br/>passage number + reason"]
    J -. "failure / budget spent" .-> V
    J -.-> V
```

| Module | Responsibility |
|---|---|
| `groundcheck/verifiers/evidence.py` | Chunk evidence into sentences; keep the top 5 for the claim (no ranking when there are ≤ 5); remember which evidence text each came from |
| `groundcheck/retrieval/models.py` | `NLIModel`: pinned DeBERTa-v3 NLI ONNX exports (fp32 and int8), softmax probabilities per class |
| `groundcheck/verifiers/nli.py` | Scores (concat or max mode) and the two-threshold decision rule |
| `groundcheck/verifiers/llm_judge.py` | Prompt, JSON schema, validation; quote taken from our passage, not the model |
| `groundcheck/verifiers/cascade.py` | NLI first; LLM judge below a confidence threshold; NLI verdict kept if the judge fails |
| `groundcheck/llm/budget.py` | Spending cap around any LLM client; refusals are ordinary `LLMError`s, so callers fall back |
| `groundcheck/verifiers/factory.py` | Names → verifiers with the dev-tuned settings; checked against `eval/configs/` by a test |

**Default (ADR 0027):** NLI alone (`nli-xsmall`). The cascade is built and tested but is used only when an API key is set and demo mode is off, which needs the owner's approval (ADR 0013).

## Citation check (M5)

For each claim, the verifier reads each source **on its own**, so "the cited source supports it" can be told apart from "some other source does".

```mermaid
flowchart LR
    C["claim + cited ids"] --> L["for each source:<br/>verify(claim, [source text])"]
    S[sources] --> L
    L --> T{"cited source supports?<br/>other source supports?"}
    T --> ST["status: correct / wrong_source /<br/>unsupported / uncited_supported /<br/>uncited_unsupported"]
    ST --> R["CitationReport<br/>citation precision, citation recall"]
```

| Module | Responsibility |
|---|---|
| `groundcheck/citation_check.py` | `check_claim`, `check_citations`: verdict per (claim, source), statuses, answer-level precision and recall (`None` when undefined); cited sources that contradict listed separately |
| `groundcheck/evaluation/citation.py` | Binary metrics on AttributionBench: support/flag precision and recall, macro-F1, estimated vs human citation precision |
| `groundcheck/evaluation/datasets/attribution_bench.py` | Loads the pinned AttributionBench splits |

Cost: claims × sources verifier calls, so M6 caps sources per request. The verifier is the M4 default; the threshold tuning on AttributionBench dev kept it unchanged.

## Source credibility (M5)

```mermaid
flowchart LR
    U[URL] --> D["domains.classify<br/>site type + rule"]
    X[page text] --> G["signals<br/>satire cues, byline, date"]
    CR[citation report] --> A["agreement<br/>other sites supporting the same claims"]
    D --> SC["scorer.score_source<br/>50 + points, clamp, level"]
    G --> SC
    A --> SC
    SC --> O["CredibilityScore<br/>score, level, reasons, disclaimer"]
```

| Module | Responsibility |
|---|---|
| `groundcheck/credibility/domains.py` | Host parsing, label-aligned domain matching, registrable domain, ordered site-type rules |
| `groundcheck/credibility/data/` | Vendored OpenSources satire list (LGPL-3.0) with licence and notice |
| `groundcheck/credibility/signals.py` | Satire self-descriptions, byline, date (regex, matched text returned) |
| `groundcheck/credibility/scorer.py` | Weights, `score_source`, `agreement`, levels, `DISCLAIMER` |
| `groundcheck/evaluation/credibility.py` | Accuracy, coverage, precision when asserting, level accuracy |

The score describes the kind of source only; the disclaimer is part of every score object. Every weight and list: [CREDIBILITY.md](CREDIBILITY.md).

## Life of a check request (M6)

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API (api/main.py)
    participant R as Redis
    participant W as Web pages
    participant L as Library (groundcheck/pipeline.py)
    participant P as Postgres
    U->>A: POST /check {answer, sources}
    A->>R: rate limit (INCR + EXPIRE)
    opt source given as URL only
        A->>W: robots.txt, then the page (parallel, per-host spacing)
    end
    A->>A: wait for a CPU slot (semaphore)
    A->>L: Checker.check(answer, sources)
    L->>L: extract claims (rules, or LLM in paid mode)
    loop each claim × each source
        L->>R: cached verdict?
        alt miss
            L->>L: evidence selection + NLI (LLM judge if unsure, paid mode only)
            L->>R: store verdict (TTL)
        end
    end
    L->>L: aggregate verdicts, citation statuses, credibility, weakest sources, fixes
    A->>R: add LLM spend (paid mode)
    A->>P: save check (answer + report JSONB)
    A-->>U: {id, report}
```

| Module | Responsibility |
|---|---|
| `api/main.py` | App factory, endpoints, rate limit, URL loading, concurrency slots, paid/free pipeline choice |
| `api/schemas.py` | Request/response bodies and limits |
| `api/backends.py` | Cache, rate limiter, spend ledger, check store: Redis/Postgres or in-memory ([ADR 0032](adr/0032-api-backends-and-limits.md)) |
| `groundcheck/pipeline.py` | `Checker`: claims → per-source verification → report; aggregation, weakest sources, fixes ([ADR 0030](adr/0030-answer-report.md)) |
| `groundcheck/report.py` | Report data models and disclaimers |
| `groundcheck/verifiers/cache.py` | `CachingVerifier`, cache key, in-memory LRU |
| `groundcheck/fetch.py` | Polite, SSRF-safe fetching and HTML-to-text ([ADR 0031](adr/0031-url-fetching-policy.md)) |

## Web app (M7)

A thin Next.js client ([ADR 0018](adr/0018-nextjs-frontend.md), [ADR 0033](adr/0033-web-app-structure.md)). It renders the API's `CheckReport` and does no checking itself.

```mermaid
flowchart LR
    subgraph build["Build time (committed files)"]
        O["api/export_openapi.py"] --> OJ["web/openapi.json"]
        OJ -->|npm run gen:types| TS["src/lib/api-schema.ts"]
        RUNS["eval/results/*/run.json<br/>bench/results/*"] -->|eval/build_dashboard.py| EJ["src/data/evaluation.json"]
        GI["eval/gallery + RAGTruth"] -->|"eval/build_gallery.py<br/>(real pipeline)"| XJ["src/data/examples.json"]
    end
    subgraph site["Next.js pages"]
        CHECK["/ check form"] -->|POST /check| API[(API)]
        SHARE["/checks/[id]"] -->|GET /checks/id| API
        GAL["/examples, /examples/[id]<br/>(static)"]
        DASH["/evaluation (static)"]
    end
    TS --> CHECK
    XJ --> GAL
    EJ --> DASH
```

| Page | What it shows | Needs the API? |
|---|---|---|
| `/` | Answer and sources form (text or URL, up to 5), then the report: summary tiles, the answer with each claim highlighted by verdict, an evidence panel for the selected claim, fixes, source cards with every credibility line, and all disclaimers | yes |
| `/examples`, `/examples/[id]` | Saved reports for 3 constructed and 4 real (RAGTruth) answers, with human-annotated spans shown next to our verdicts | no (built at build time) |
| `/evaluation` | Test-split results with 95% intervals, a reliability diagram, a confusion matrix, latency and the "not measured yet" list, each row linked to its run and commit | no |
| `/checks/[id]` | A saved check, loaded from the API | yes |

Drift guards: `tests/test_web_data.py` (OpenAPI file, dashboard data, gallery inputs and report validity) and the CI web job (types regenerated, typecheck, Vitest, production build).

## Configuration

All runtime configuration comes from environment variables with the prefix `GROUNDCHECK_` (`groundcheck/config.py`, template in `.env.example`). Secrets are never committed. Safe defaults: **demo mode on** and no LLM key, so a fresh clone never spends money.

## Caching (M6)

Verdicts are cached per (claim, source text) under `verdict:` + SHA-256 of the verifier's name, version and params, the claim and the evidence ([ADR 0015](adr/0015-redis-for-caching.md)). A version or setting change gives new keys, so stale verdicts are never served. Degraded results (a stage fell back) are not cached. Cache errors never fail a check. TTL 7 days. Redis when available, else an in-process LRU of 10,000 entries.

## Cost controls (M6)

1. **Demo mode on by default:** no paid calls; rules + local NLI.
2. **Paid mode** needs a key *and* demo mode off; the LLM judge only sees claims the NLI model is unsure about (cascade).
3. **Daily cap** shared through Redis; each request's client is capped at what is left; the ledger fails closed.
4. **Rate limit** per client per minute; **concurrency cap** per process.
5. **Cache** on (claim, source) pairs: a repeated check costs nothing.

## Deployment (M9)

```mermaid
flowchart LR
    DEV["Developer laptop"] -->|docker compose up| STACK["api + postgres + redis<br/>(full checker)"]
    GH["Push to main"] --> CI["GitHub Actions<br/>ruff · mypy · pytest · live backends<br/>web: types, tsc, vitest, build<br/>eval smoke (RAGTruth dev, 40 claims)<br/>API image: build, offline /health, /ready, /check"]
    CI -->|"all green"| DW["deploy-web"]
    DW -->|"vercel deploy --prod"| SITE["Vercel Hobby: static site, no API<br/>examples · evaluation · check page notice"]
    DW -->|"curl live pages"| SITE
```

The public deployment costs $0 and has no live API ([ADR 0035](adr/0035-zero-cost-deployment.md)). The API image is production-ready: models baked in, offline at run time, `$PORT`, health check. It is built and exercised on every push, and [DEPLOYMENT.md](../DEPLOYMENT.md) has the steps to host it on a 1 GB instance with Postgres and Redis.
