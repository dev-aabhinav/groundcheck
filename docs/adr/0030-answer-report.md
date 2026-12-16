# 0030: The answer report: per-source verdicts aggregated per claim, groundedness, weakest sources and rule-based fixes

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M6

## Context
`POST /check` must return more than a list of verdicts: a headline number, which sources are weakest, and what would fix the answer. The citation check (ADR 0028) already verifies every claim against every source on its own. Each verification costs about 60 ms on a CPU (benchmark below), so the number of model calls per request matters.

## Decision
- **One verification per (claim, source).** The same results give the claim's verdict, its citation status and the agreement signal for credibility.
- **Claim verdict by a fixed rule:** supported if any source supports (most confident one is the evidence and quote); else contradicted if any source contradicts; else not enough info. Sources that disagree are listed and produce a "sources disagree" fix.
- **Groundedness** = claims some source supports ÷ claims (`None` with no claims). Plain share, no weighting, so it is easy to explain.
- **Weakest sources:** sources with a concrete problem (unreadable, low credibility level, or cited for claims they do not support), worst first, at most 3, each with its reasons.
- **Fixes:** deterministic rules over statuses, ordered by severity: contradicted → sources disagree → missing or wrong source → unreadable / unsupported citation → no support → add citation → support only from low-credibility sources. Each fix names its claim and source.
- **Disclaimers** travel in every report: what grounding means, that citation precision is an estimate with a known downward bias, and the credibility disclaimer.
- **Limits:** at most 15 claims (the rest are listed as not checked in `meta.notes`), 5 sources, 5,000-character answers, 50,000-character sources.

## Alternatives considered
| Option | Why rejected |
|---|---|
| A separate joint verification over all sources per claim (as evaluated in M4) | One more model call per claim (+1/n of the cost); and it cannot say *which* source supports. Kept as the benchmark setting, documented as a difference |
| Weighted groundedness (by confidence or check-worthiness) | Harder to explain; confidence is not calibrated (ECE 0.53 on RAGTruth) |
| LLM-written suggestions ("rewrite this sentence…") | Paid, not reproducible, may invent facts; rules are traceable to a report line |
| Return every source as "weak" with a score | Users need the few that matter; the full list with scores is still in `sources` |

## Consequences
- A claim that needs two sources together is not seen as supported (each source is read alone). Not measured yet; documented in EVALUATION.
- Cost per request is claims × sources verifications: on 30 real RAGTruth QA answers, 15.3 verifications and 0.94 s mean (p95 2.18 s) cold, 0.01 s warm (`bench/results/2026-12-16_api_latency/`).
- The fix rules and their order are product decisions in one function, covered by tests.

## How I would explain this in an interview
Every claim is checked against every source once, and those results feed three outputs: the verdict, the citation status and source agreement. The report turns them into one number (share of claims supported), the few weakest sources with reasons, and a to-do list made by plain rules, so every suggestion can be traced to a verdict.
