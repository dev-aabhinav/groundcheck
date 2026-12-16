# Hand-labelled credibility set

Real URLs with a site-type label, used to measure the site-type rules in
`groundcheck/credibility/domains.py` (`eval/run_credibility_eval.py`).

| File | Items | Where the URLs come from |
|---|---|---|
| `dev.jsonl` | 70 | AttributionBench **dev** references: 70 distinct hosts, shuffled with seed 0 |
| `test.jsonl` | 60 | AttributionBench **test** references, hosts not in dev, shuffled with seed 1; the first 70 were looked at while the rules were written and are **excluded**; the 60 items are drawn from the remaining 304 hosts with seed 2 |

AttributionBench (osunlp/AttributionBench, Apache-2.0) is pinned in
`groundcheck/evaluation/sources.py`. Its references are text passages; a URL
was taken from a reference only when it was written in the text. One item per
host, so a site that appears often does not dominate.

Each line: `id`, `split`, `url`, `site_type` (the gold label), `note` (why,
when the label needed judgement).

## How the labels were made

- Labels follow `GUIDELINES.md`, from what each site is, using only the URL
  and general knowledge. No page was fetched.
- Labels were drafted by the developer and are **awaiting review by a second
  person**. Disagreements will be recorded here, not silently fixed.
- Order of work: the dev set was labelled and used to adjust the rules; the
  rules were then committed; only after that commit was the test sample drawn
  and labelled. The test set was scored once.

## Known weaknesses

- **Circularity.** The same person wrote the rule lists and the labels. The
  test sample was drawn after the rules were frozen, which limits but does not
  remove this: the labeller's idea of "news" or "academic" also shaped the
  lists.
- **Small.** 60 test items give wide confidence intervals, and rare types
  (satire, forum) barely appear. Satire detection is not measured here: no
  sampled URL was a satire site.
- **Domain.** The URLs come from question-answering datasets (health,
  science, law, business), not from AI search answers in general.
- **Single labeller, no agreement figure yet** (not measured).
