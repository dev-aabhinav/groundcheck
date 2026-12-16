# Source credibility

GroundCheck gives every source a **credibility score** from 0 to 100, a
level (high / medium / low) and the list of reasons behind it. This page
lists every signal, its weight, where it comes from, worked examples, how
well it was measured, and what it cannot do.

## Disclaimer (shown in the UI next to every score)

> Credibility is a rough signal about the kind of source (for example a
> government site, a news organisation, a forum or a satire site), built from
> simple published rules. It is not a judgement of whether this page or
> publisher is accurate, and a high score does not make a claim true.

The same text is `groundcheck.credibility.DISCLAIMER` and travels with every
score object, so the API and the frontend cannot show a score without it.

What the score is for: telling a reader "this claim rests on a forum post"
or "this source is a known satire site" at a glance. What it is not: a
verdict on a publisher, a ranking of news outlets, or a replacement for
checking the claim against the text. That is the job of the claim check
(the NLI verifier), which reads the page itself.

## How the score is built

```mermaid
flowchart LR
    U[Source URL] --> T[Site type rules]
    X[Page text] --> S[Satire cues]
    X --> A[Byline]
    X --> D[Date]
    C[Citation check results] --> G[Agreement with other sites]
    T --> P[Points]
    S --> P
    A --> P
    D --> P
    G --> P
    P --> R["Score = 50 + sum of points, clamped to 0..100<br/>with every reason listed"]
```

Every source starts at **50** (neutral: we know nothing). Each signal adds or
removes points and writes one line of explanation. The total is clamped to
0–100. Anyone can recompute a score by hand from its reasons.

| Level | Score |
|---|---|
| high | 70 or more |
| medium | 40 to 69 |
| low | below 40 |

Code: `groundcheck/credibility/` (`domains.py` site type, `signals.py` text
signals, `scorer.py` points and reasons). Weights are module constants in
`scorer.py`; tests in `tests/test_credibility.py` check the arithmetic.

## The signals

### 1. Site type (from the URL)

The host name, and sometimes the path, decides the kind of site. Rules are
tried in this order and the first match wins:

| Order | Site type | Points | Rule | Source of the rule |
|---|---|---|---|---|
| 1 | satire | **−40** | domain (or domain + path) on the satire list | OpenSources, see below |
| 2 | official | **+30** | government suffix: `.gov`, `.mil`, `.int`, `gov.uk`, `gov.au`, `gc.ca`, `gouv.fr`, `europa.eu` and others (full list in `domains.py`); US state sites `*.state.xx.us` | domain registration rules of each country |
| 3 | official | **+30** | intergovernmental organisations on non-government domains (`un.org`, `unesco.org`, `imf.org`, `worldbank.org`, `oecd.org`, `wto.org`, `ilo.org`, …) | curated list |
| 4 | encyclopedia | **+20** | `wikipedia.org`, `britannica.com`, `newworldencyclopedia.org`, `scholarpedia.org`, `encyclopedia.com`, `plato.stanford.edu`, `iep.utm.edu` | curated list |
| 5 | social media | **−20** | social networks, video platforms and user-upload document sites (`youtube.com`, `x.com`, `facebook.com`, `linkedin.com`, `scribd.com`, `slideshare.net`, `academia.edu`, …) | curated list |
| 6 | academic | **+25** | research publishers, preprint servers and scholarly databases (`nature.com`, `plos.org`, `springer.com`, `arxiv.org`, `jstor.org`, `openstax.org`, …) | curated list |
| 7 | academic | **+25** | academic suffix: `.edu`, `ac.uk`, `ac.jp`, `edu.au`, … | domain registration rules |
| 8 | news | **+20** | established news organisations (about 60: wire services, public broadcasters, national papers) | curated list, criteria below |
| 9 | forum | **−15** | discussion and Q&A sites (`stackexchange.com`, `stackoverflow.com`, `reddit.com`, `quora.com`, …) | curated list |
| 10 | blog | **−10** | blog platforms (`wordpress.com`, `blogspot.com`, `medium.com`, `substack.com`, …) | curated list |
| 11 | blog | **−10** | the URL presents the page as a blog: host starts with `blog.`, or the path starts with `/blog/` or `/blogs/` | URL convention |
| 12 | blog | **−10** | date-archive path `/YYYY/MM/...`, which blog software uses for posts | URL convention |
| 13 | other | **0** | nothing matched | – |

Why these weights: they follow how much editorial process the **kind** of
site usually has before something is published. Government and academic
publishing has formal review; encyclopedias and news organisations have
editors and corrections policies; blogs, forums and social posts usually have
none; satire is written to be untrue. "Other" (companies, charities, personal
sites, unknown) gets 0: knowing nothing about a site is not evidence against
it.

Why the order: satire first, because a satire site can sit on any domain;
government before academic, because `.gov` research agencies are government
bodies; the user-upload list before the `.edu` suffix, because `academia.edu`
hosts anyone's uploads; curated lists before the URL conventions, so
`nytimes.com/2024/05/...` stays news.

**News list criteria.** National or international outlets, wire services and
public broadcasters with a named editorial staff and a public corrections
policy. The list is short on purpose. A news site that is missing (most
local papers, for example) is "other" and loses nothing. The list is not a
ranking and says nothing about political leaning.

**Satire list.** `groundcheck/credibility/data/satire_domains.txt`: the 108
domains whose primary type is "satire" in **OpenSources**
(github.com/BigMcLargeHuge/opensources, `sources/sources.json` at commit
`77dad6d`, SHA-256 `b672d1fe…`), a curated resource led by Melissa Zimdars
(Merrimack College). Licence LGPL-3.0; the file keeps that licence (see
`data/NOTICE.md`). Only the primary type is used: 17 more domains have
satire as a second or third tag next to labels such as "fake" or
"conspiracy", which describe something else. The list is a **2017
snapshot**: sites close, change hands or change style, and being on it only
means OpenSources tagged the site as satire then.

### 2. Satire cues (from the page text)

**−30, applied once**, if the page describes itself as satire. Only
self-descriptions count, such as "this article is satire", "a satirical news
site", "for entertainment purposes only", "all articles are fictional", "not
to be taken seriously" (full list: `SATIRE_CUES` in `signals.py`). Plain words
like "satire" or "parody" do not count, so a news story *about* a satire show
is not penalised. Source: the disclaimers satire sites commonly print.

### 3. Author (from metadata or the text)

**+5** if there is a named author: a byline such as "By Jane Smith",
"Written by J. Smith" or "Author: Jane Smith" on its own line in the first
2,000 characters (two to four capitalised words), or an author given by the
caller (for example from HTML metadata). 0 and the reason "no author found"
otherwise. Why: a named author is someone accountable for the text.

### 4. Date (from metadata or the text)

**+5** if there is a date: `2024-03-05`, `March 5, 2024` or `5 March 2024` in
the first 2,000 characters, ignoring years after the current one, or a date
given by the caller. 0 otherwise. Why: a reader can only judge whether
information is out of date if it is dated. The score does not reward recent
dates: an old but correct page is still correct.

### 5. Agreement with other independent sources

**+5 per other site, at most +10.** After the citation check, for each source
we count how many *other sites* also support at least one of the claims it
supports (the largest count over its claims). Pages on the same registrable
domain (`news.bbc.co.uk` and `bbc.co.uk`) count as one site, so copies within
a site cannot inflate agreement. Not computed (no reason line) when there is
only one source. Why capped: agreement shows consensus among the sources the
answer used, not truth; several sites can repeat the same mistake.

## Worked examples

Computed by `score_source` (dates relative to 2026-12-16; the first two use
an `agreeing_sites` value as the citation check would supply it).

| Source | Reasons | Score | Level |
|---|---|---|---|
| `https://www.cdc.gov/flu/about/index.html`, text dated 2024-03-05, two other sites support its claims | official: suffix `.gov` (+30); no author (0); dated 2024-03-05 (+5); 2 other sites agree (+10) | 95 | high |
| `https://www.example.com/blog/flu-myths`, "By Sam Lee", "Jan 9, 2025", no agreement | blog: "blog" in path (−10); author Sam Lee (+5); dated (+5); no other site agrees (0) | 50 | medium |
| `https://www.reddit.com/r/flu/comments/abc`, no byline or date | forum: reddit.com (−15); no author (0); no date (0) | 35 | low |
| `https://www.theonion.com/article` | satire: on the OpenSources list (−40); no author; no date | 10 | low |
| an unknown site whose page says "this website is satire" | other (0); satire cue (−30); no author; no date | 20 | low |

## How well it works (measured)

Only the site-type signal is measured; it is the biggest part of the score.
Set: real URLs from AttributionBench references, labelled by site type
following `eval/credibility/GUIDELINES.md` (details and weaknesses in
`eval/credibility/README.md`). The test sample was drawn after the rules
were committed and scored once.

Run `eval/results/2026-12-16_credibility_test/` (60 URLs, 95% bootstrap
intervals):

| Metric | Test |
|---|---|
| Accuracy (site type) | 0.783 [0.683, 0.883] |
| Coverage: rules name a type other than "other" | 0.233 [0.133, 0.350] |
| Precision when a type is named | 1.000 [1.000, 1.000] (14 of 14) |
| Level accuracy (URL only) | 0.850 [0.767, 0.933] |
| Macro-F1 over gold types | 0.580 [0.398, 0.805] |

Reading: when the rules name a type, they agreed with the label every time
in this sample, but they stay silent ("other") on most URLs that have a
type: 4 of 5 news sites (a sports network, a state broadcaster, a radio
programme and a business magazine, none on the list), 4 of 6 blogs (blogs with
no "blog" or date archive in the URL), 2 of 6 academic sites (journals on
unknown domains), a UN agency's site on a `.org` domain, an encyclopedia
mirror and a document-upload site. The dev set (70 URLs, used to
adjust the rules, so optimistic) gave accuracy 0.886 and coverage 0.429
(`eval/results/2026-12-16_credibility_dev/`).

Not measured yet: satire detection on real pages (no satire site was in
the sample), satire cues, byline and date detection on real pages (the set has
URLs only), the agreement signal, and labeller agreement (one labeller so
far).

## Limitations and biases

- **Kind, not quality.** Two pages of the same kind get the same site-type
  points however careful each one is. A wrong government page scores high; a
  correct forum answer scores low.
- **List coverage is uneven.** The lists favour large, English-language,
  Western outlets and institutions. Most local news, non-English sites and
  smaller publishers fall to "other" (0 points). That costs them nothing, but
  it gives listed sites an advantage over equally careful unlisted ones.
- **Who decided.** The news and academic lists were written by the
  developer, with the criteria above. The satire list is OpenSources' 2017
  judgement.
- **Suffixes are not ownership.** `.edu` includes student and personal
  pages; `.gov` includes every agency, whatever the content. Public bodies on
  ordinary domains (for example `.org.uk`) are missed.
- **The blog URL rules are crude.** A news site not on the list that uses
  `/YYYY/MM/` URLs is called a blog (−10).
- **Text cues are easy to miss or fake.** A satire site without a
  disclaimer gets no cue penalty; a page can claim an author and a date that
  are false.
- **Agreement is not independence.** Different sites often copy the same
  wire story or press release; GroundCheck cannot tell.
- **Circularity in the evaluation.** One person wrote the lists and the
  labels (see `eval/credibility/README.md`).

## Changing a weight or a list

Change the constant or the list in `groundcheck/credibility/`, update the
tables on this page, re-run `eval/run_credibility_eval.py --split dev`, and
record the reason in an ADR. Do not re-run test to choose between versions.
