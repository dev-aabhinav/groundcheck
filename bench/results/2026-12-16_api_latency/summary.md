# POST /check latency (in-process, real NLI, in-memory backends)

Date: 2026-12-16T13:38:37Z · 30 RAGTruth QA answers · commit `90e3cf6`

Command: `uv run python bench/api_latency.py`

Model load + warm-up: 1.7 s

| Pass | Mean | p50 | p95 | Max | Claims / request | Verifications / request | ms / verification |
|---|---|---|---|---|---|---|---|
| cold | 0.94 s | 0.81 s | 2.18 s | 2.99 s | 5.1 | 15.3 | 61.7 |
| warm | 0.00 s | 0.00 s | 0.01 s | 0.01 s | 5.1 | 15.3 | 0.3 |

Hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 4 logical CPUs
