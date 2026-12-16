# 0029: Source credibility is an additive score from published rules, with every reason shown

- **Status:** accepted
- **Date:** 2026-12-16
- **Milestone:** M5

## Context
Readers of an AI search answer want to know what *kind* of source a claim rests on: a government page, a journal, a forum post, a satire site. The brief requires a transparent score per source from explainable signals (site type, a documented satire list with its source, satire cues in the text, author and date, agreement with other independent sources), every score showing its reasons, and a disclaimer that it is never a truth verdict on a publisher. It must run on a CPU laptop with no paid service.

## Decision
- **Additive points.** Every source starts at 50. Site type adds −40 (satire) to +30 (official); a satire self-description in the text −30; a named author +5; a date +5; agreement +5 per other independent site, at most +10. Clamped to 0–100; high ≥ 70, medium 40–69, low < 40. Each signal writes a reason line, and the disclaimer travels with every score object.
- **Site type from ordered rules**: domain suffixes (`.gov`, `ac.uk`, …), short curated lists (intergovernmental bodies, encyclopedias, user-upload and social platforms, academic publishers, about 60 established news organisations, forums, blog platforms), then URL conventions (`/blog/`, `/YYYY/MM/`). No match means "other", 0 points.
- **Satire list**: the 108 OpenSources domains whose primary type is satire, vendored with its LGPL-3.0 licence and pinned commit.
- **Measured** on a hand-labelled set of real URLs from AttributionBench references, with the test sample drawn after the rules were committed.
- Everything is documented in `docs/CREDIBILITY.md`.

## Alternatives considered
| Option | Why rejected |
|---|---|
| A learned classifier (e.g. on page text) | Not explainable line by line; needs a labelled training set we do not have; would learn publisher prejudices from its data |
| Third-party reliability ratings (commercial rating services) | Paid, licence terms restrict reuse, and the product would repeat someone else's verdict on publishers, which the brief rules out |
| Media bias and reliability lists that rate individual outlets | They rate publishers, which is a truth-adjacent verdict; licences unclear |
| Ask the LLM judge to rate the source | Paid, not reproducible, cannot show a stable reason |
| Multiplicative or weighted-average score | Harder to recompute by hand; additive points read as a receipt |
| Penalise unknown sites | Knowing nothing about a site is not evidence against it, and it would punish small and non-English publishers further |
| Use all 125 OpenSources domains that carry any satire tag | 17 have satire only as a secondary tag next to "fake" or "conspiracy", which describe something else |

## Consequences
- Every score can be recomputed and challenged from its reasons; changing a weight is a one-line change plus a docs update.
- Coverage is low: on test the rules name a type for 23% of URLs (precision 14/14 when they do). Unlisted sites lose nothing, but listed ones gain, which favours large English-language institutions. Documented as a bias.
- The lists need maintenance and the satire list is a 2017 snapshot.
- Satire cues, byline and date detection, and agreement are unit-tested but not measured on real pages yet.
- The vendored list keeps its LGPL licence inside an MIT project; it is a separate data file anyone can replace.

## How I would explain this in an interview
Credibility is a receipt, not a verdict: start at 50, add points for the kind of site and a few visible signs, and print every line. I chose published rules over a model because a user has to be able to see why a source scored low and argue with it. On held-out real URLs the rules were right every time they named a type, but they named one for only about a quarter of sites, so the honest summary is "precise, low coverage".
