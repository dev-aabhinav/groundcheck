# Evaluation

How GroundCheck is measured: datasets, label mapping, splits, metrics, results and their limits. Every number here is generated from a `run.json` in `eval/results/` by `eval/results_table.py`; nothing is typed by hand.

GroundCheck checks whether claims are **supported by the given sources**. These evaluations measure exactly that question, never "is the claim true?".

## Analogy

The editor-in-chief tests each fact-checker on old drafts whose correct verdicts are already known. The *dev* pile is for practice and for adjusting methods; the *test* pile stays sealed until a method is final and is opened once. Scores come with error bars, because a different pile of drafts would give slightly different scores.

## Data flow through the harness

```mermaid
flowchart LR
    A["Pinned raw files<br/>(revision + SHA-256)"] -->|prepare_data.py| B["Frozen manifests<br/>eval/splits/*.jsonl (committed)"]
    A --> C["Loaders<br/>raw + manifest → EvalExample"]
    B --> C
    C --> D["Verifier.verify(claim, evidence)"]
    D --> E["Predictions<br/>label, confidence, latency, cost"]
    E --> F["Metrics + group bootstrap CIs"]
    F --> G["eval/results/&lt;date&gt;_&lt;dataset&gt;_&lt;split&gt;_&lt;verifier&gt;/<br/>run.json · predictions.jsonl · summary.md"]
    G --> H["results_table.py → README / this page"]
```

```mermaid
sequenceDiagram
    participant U as Developer
    participant R as run_eval.py
    participant L as Loader
    participant V as Verifier
    participant M as Metrics
    participant F as results folder
    U->>R: --dataset fever --split dev --verifier word_overlap
    R->>R: refuse test split unless --confirm-test
    R->>L: load manifest + checksum-verified raw data
    L-->>R: EvalExamples (labels cross-checked against manifest)
    loop every example
        R->>V: verify(claim, evidence) (timed)
        V-->>R: label, confidence, quote, cost
    end
    R->>M: metrics + 1,000 bootstrap resamples (by group)
    R->>F: run.json (command, commit, dirty flag, hardware, metrics)
    R->>F: predictions.jsonl, summary.md
```

## Datasets and licences

| Dataset | What it is | Source (pinned) | Licence | How we use it |
|---|---|---|---|---|
| FEVER, gold-evidence version | Claims written about Wikipedia by crowd workers, labelled SUPPORTS / REFUTES / NOT ENOUGH INFO with evidence sentences (Thorne et al., 2018). For NOT ENOUGH INFO claims, this version (Atanasova et al., 2020) adds sentences retrieved by the Papelo FEVER system (Malon, 2018). | [copenlu/fever_gold_evidence](https://huggingface.co/datasets/copenlu/fever_gold_evidence) @ `a6b8d89` | CC BY-SA 3.0 (Wikipedia-derived; the card also lists GPL-3.0) | Verifier accuracy on clean, single-claim inputs with given evidence. |
| RAGTruth | ~18k real LLM responses written from retrieved context (QA, summaries, data-to-text), with human-annotated hallucination spans (Niu et al., 2024). | [ParticleMedia/RAGTruth](https://github.com/ParticleMedia/RAGTruth) @ `c103204` | MIT (the underlying contexts come from MS MARCO, news articles and Yelp data, which have their own terms) | Realistic AI answers: sentence-level grounding against the context the model actually had. |

Raw files are downloaded by `eval/prepare_data.py` into the git-ignored `data/raw/` and verified against SHA-256 checksums pinned in `groundcheck/evaluation/sources.py`. Only manifests (ids, spans, labels) and results are committed. Example claims quoted below from FEVER are Wikipedia-derived text under CC BY-SA 3.0.

The hand-labelled source-credibility set is added in M5.

## Label mapping

| Our label | FEVER | RAGTruth (per sentence) |
|---|---|---|
| `supported` | SUPPORTS | no annotated hallucination span overlaps the sentence |
| `contradicted` | REFUTES | a *Conflict* span (Evident or Subtle) overlaps the sentence |
| `not_enough_info` | NOT ENOUGH INFO | a *Baseless Info* span overlaps, and no Conflict span does |

RAGTruth details:
- Conflict wins over Baseless Info when both overlap one sentence: "the source says otherwise" is the more serious finding.
- Spans marked `implicit_true` (true in the world but not in the context) stay `not_enough_info`, because we judge support by the sources, not truth.
- Responses with `quality` other than `good` (refusals, truncated outputs) are excluded.
- Sentences come from `groundcheck.text.split_sentences`; pieces with fewer than 4 words or ending in ":" are dropped as fragments or headings. Spans are frozen in the manifest, so later splitter changes cannot change the benchmark.
- The evidence is the full context the model was given (for QA, the passages, not the question).

## Splits

All sampling uses seed 13 and is stratified. Build statistics are in `eval/splits/*.meta.json`.

| Split | Drawn from | Size | Labels (supported / contradicted / not enough info) |
|---|---|---|---|
| FEVER dev | copenlu `valid` | 1,000 claims | 334 / 332 / 334 |
| FEVER test | copenlu `test` | 2,000 claims | 667 / 665 / 668 |
| RAGTruth dev | RAGTruth `train` split, 50 responses per task | 991 sentences in 150 responses | 869 / 58 / 64 |
| RAGTruth test | RAGTruth `test` split, 150 responses per task | 2,976 sentences in 450 responses | 2,719 / 114 / 143 |

Leakage controls:
- **FEVER train overlap:** the NLI models evaluated in M4 may have been trained on FEVER train. Claims whose normalised text also appears in FEVER train are removed: 1 from the dev pool, 10 from the test pool.
- **Duplicates:** a FEVER claim can appear in several rows (one per alternative evidence set); we keep one row per original claim. FEVER original-claim ids do not overlap between copenlu train, valid and test.
- **RAGTruth:** dev comes from RAGTruth's train split and test from its test split; they share no source documents. We never train on either.
- **Process:** methods and thresholds are chosen on dev only. `run_eval.py` refuses the test split without `--confirm-test`, and `show_errors.py` warns when shown test errors. Each method is run on test once it is final.

## Metrics

| Metric | Question it answers | Why it is reported |
|---|---|---|
| **Macro-F1** (headline) | Average of the per-label F1 scores | Treats all three labels equally, so a verifier cannot score well by ignoring the rare `contradicted` label. |
| **Flag precision / recall** | Treating "not supported" (contradicted + not enough info) as the positive class: of claims we flag, how many deserved it; of claims that deserved a flag, how many we caught | The product question: is a red/yellow highlight trustworthy, and how many problems slip through? |
| Per-label precision / recall / F1 and confusion matrix | Where exactly the errors are | Error analysis |
| Accuracy | Share of exact label matches | Reported, but never the headline (see results: the majority baseline wins on accuracy on RAGTruth). |
| **ECE** (expected calibration error, 10 equal-width bins) | Does "80% confident" mean right 80% of the time? | Needed for the cascade (M4), which escalates low-confidence claims. Lower is better, but low ECE alone says nothing about usefulness. |
| Latency per claim (mean, p50, p95) | Wall-clock time of each `verify` call on the recorded hardware | Latency budget |
| Cost per 1,000 claims | Sum of API cost reported per call | Cost budget; 0 for local methods |

**Confidence intervals:** 95% percentile bootstrap with 1,000 resamples and seed 0. Resampling is done **by group**: whole FEVER claims (one per group after deduplication) and whole RAGTruth responses. Sentences of the same response are not independent; resampling them one by one would make intervals too narrow.

Metric code is checked against scikit-learn in `tests/test_metrics.py`.

## Results

Hardware for all runs below: Intel Xeon @ 2.30GHz, 4 logical CPUs, Python 3.12 (recorded in each `run.json`). Latency for these baselines is shown only for completeness; they do almost no work.

### Test

| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy | ECE | Latency/claim (mean) | Cost/1k claims | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fever | test | majority | 2000 | 0.167 [0.159, 0.174] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.334 [0.313, 0.353] | 0.666 [0.647, 0.687] | 0.00 ms | $0.00 | [2026-12-13_fever_test_majority](../eval/results/2026-12-13_fever_test_majority/summary.md) |
| fever | test | word_overlap | 2000 | 0.332 [0.316, 0.350] | 0.908 [0.878, 0.934] | 0.259 [0.235, 0.282] | 0.432 [0.410, 0.455] | 0.289 [0.268, 0.309] | 0.01 ms | $0.00 | [2026-12-13_fever_test_word_overlap](../eval/results/2026-12-13_fever_test_word_overlap/summary.md) |
| ragtruth | test | majority | 2976 | 0.318 [0.316, 0.320] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.914 [0.900, 0.926] | 0.086 [0.074, 0.100] | 0.00 ms | $0.00 | [2026-12-13_ragtruth_test_majority](../eval/results/2026-12-13_ragtruth_test_majority/summary.md) |
| ragtruth | test | word_overlap | 2976 | 0.333 [0.318, 0.348] | 0.156 [0.130, 0.185] | 0.514 [0.448, 0.580] | 0.703 [0.676, 0.729] | 0.111 [0.088, 0.134] | 0.08 ms | $0.00 | [2026-12-13_ragtruth_test_word_overlap](../eval/results/2026-12-13_ragtruth_test_word_overlap/summary.md) |

### Dev

| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy | ECE | Latency/claim (mean) | Cost/1k claims | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fever | dev | majority | 1000 | 0.167 [0.156, 0.178] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.334 [0.305, 0.363] | 0.666 [0.637, 0.695] | 0.00 ms | $0.00 | [2026-12-13_fever_dev_majority](../eval/results/2026-12-13_fever_dev_majority/summary.md) |
| fever | dev | word_overlap | 1000 | 0.349 [0.326, 0.370] | 0.918 [0.873, 0.954] | 0.269 [0.239, 0.303] | 0.447 [0.417, 0.477] | 0.280 [0.251, 0.308] | 0.02 ms | $0.00 | [2026-12-13_fever_dev_word_overlap](../eval/results/2026-12-13_fever_dev_word_overlap/summary.md) |
| ragtruth | dev | majority | 991 | 0.311 [0.306, 0.316] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.877 [0.848, 0.904] | 0.123 [0.096, 0.152] | 0.00 ms | $0.00 | [2026-12-13_ragtruth_dev_majority](../eval/results/2026-12-13_ragtruth_dev_majority/summary.md) |
| ragtruth | dev | word_overlap | 991 | 0.355 [0.330, 0.381] | 0.244 [0.195, 0.297] | 0.598 [0.497, 0.692] | 0.693 [0.643, 0.740] | 0.126 [0.087, 0.169] | 0.08 ms | $0.00 | [2026-12-13_ragtruth_dev_word_overlap](../eval/results/2026-12-13_ragtruth_dev_word_overlap/summary.md) |

The word-overlap threshold (0.45) was chosen on the two dev splits (best mean macro-F1 over thresholds 0.05–0.95); the grid is in `eval/configs/word_overlap.json`.

### What the baselines show

- **Accuracy is misleading on RAGTruth.** Always answering "supported" scores 0.914 accuracy on RAGTruth test while catching no problems (flag recall 0.000). Word overlap has lower accuracy (0.703) but catches about half the problems.
- **ECE is not usefulness.** The majority baseline has a lower ECE than word overlap on RAGTruth (0.086 vs 0.111) because most sentences really are supported. Calibration must be read together with macro-F1 and flag recall.
- **Word overlap cannot detect contradictions:** `contradicted` F1 is 0.000 everywhere, by construction.
- **Flag precision and recall swing with the base rate.** On FEVER (two thirds of claims need a flag) word overlap's flags are mostly right but it misses most problems; on RAGTruth (under 10% need a flag) most of its flags are false alarms.
- These baselines set the floor for M2–M4: test macro-F1 0.332 on FEVER and 0.333 on RAGTruth.

## Error analysis (baselines, dev split)

Real misclassified dev examples, printed with `uv run python eval/show_errors.py <dev run folder>`:

| Pattern | Example (gold → predicted) | What it tells us |
|---|---|---|
| One-token contradictions | FEVER: "Avenged Sevenfold was released on October 31, 2007." Evidence: "…released on October 30, 2007…" (contradicted → supported) | Word counting cannot see that a single number differs; needs NLI (M4). |
| Multi-hop claims | FEVER: "Uranium-235 was discovered by a person who was born after August." Evidence spans two sentences: discovered by Dempster; Dempster born August 14 (contradicted → supported) | Verifiers must combine evidence sentences. |
| Extra qualifiers | FEVER: "Hourglass is the fourteenth studio album of 2017." Evidence only says it is James Taylor's fourteenth studio album (not enough info → supported) | High overlap hides the one unsupported detail; atomic claim splitting (M2) helps. |
| Structured evidence | RAGTruth Data2txt: "…include free Wi-Fi, take-out available, outdoor seating, and parking options." against JSON business attributes (supported → not enough info) | Tokens like `WiFi` vs `Wi-Fi` and JSON keys defeat word matching; retrieval and normalisation matter (M3). |
| Non-claims labelled supported | RAGTruth QA: "Therefore, I am unable to provide more detailed guidance on this aspect of the question." (supported → not enough info) | Our mapping labels every unflagged sentence `supported`, including meta-statements. Claim extraction (M2) should drop these; this is label noise to keep in mind. |
| Judgments and opinions | RAGTruth Data2txt: "Overall, Little Dom's Seafood appears to be a decent option…" (contradicted → supported) | Evaluative sentences are hard to verify against any source. |

## Claim extraction (M2)

Claim extraction is scored separately from verification, on a small hand-labelled gold set: 18 RAGTruth answers with atomic gold claims per sentence (`eval/extraction/`, guidelines in `eval/extraction/GUIDELINES.md`). Method and its history: [ADR 0023](adr/0023-claim-extraction-evaluation.md).

```mermaid
flowchart LR
    G["gold.jsonl<br/>answers + gold claims per sentence"] --> X["extractor.extract(answer)"]
    X --> P["predicted claims<br/>(text + sentence span)"]
    G --> M{"covers?<br/>same sentence<br/>≥75% of gold words<br/>≥50% of distinctive words"}
    P --> M
    M --> R["recall · precision · atomicity<br/>check-worthy P/R<br/>bootstrap over answers"]
```

| Metric | Question it answers |
|---|---|
| Claim recall | What share of gold claims does some predicted claim state? |
| Claim precision | What share of predicted claims state at least one gold claim? |
| Gold claims per matched prediction | How many facts does a matching prediction bundle? 1 is atomic. |
| Check-worthy precision / recall | Did the extractor pick the sentences that hold claims? |

Run with `uv run python eval/run_extraction_eval.py --extractor rule_based --split dev` (test needs `--confirm-test`).

| Split | Extractor | Answers | Gold claims | Predicted claims | Claim recall | Claim precision | Gold claims per matched prediction | Check-worthy precision | Check-worthy recall | Cost | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dev | rule_based | 6 | 103 | 47 | 0.466 [0.312, 0.735] | 0.511 [0.333, 0.784] | 2.000 [1.464, 2.786] | 0.957 [0.920, 1.000] | 1.000 [1.000, 1.000] | $0.0000 | [2026-12-13_extraction_dev_rule_based](../eval/results/2026-12-13_extraction_dev_rule_based/summary.md) |
| test | rule_based | 12 | 190 | 87 | 0.689 [0.557, 0.796] | 0.667 [0.569, 0.767] | 2.259 [1.965, 2.619] | 0.897 [0.830, 0.961] | 1.000 [1.000, 1.000] | $0.0000 | [2026-12-13_extraction_test_rule_based](../eval/results/2026-12-13_extraction_test_rule_based/summary.md) |

**LLM extractor: not measured yet.** It needs a paid API call, and no API key or spend has been approved (ADR 0013 is still "proposed").

What the rule-based numbers show:
- **It finds the right sentences.** Check-worthy recall is 1.000 on both splits: every sentence with a gold claim yields a claim. Precision is below 1 because meta sentences longer than four words ("Here is a summary of the article in 200 words or less:" is caught; "Unable to answer based on given passages." is not) are kept.
- **It does not split facts.** Each matching sentence bundles about two gold claims (2.259 on test), so a verifier sees "Slager has been fired and charged with murder" as one unit.
- **It cannot resolve pronouns.** On dev, 18 of 21 gold claims of one data-to-text answer are missed because its sentences start with "It" or "The restaurant"; a verifier would have to guess what "It" is.
- **Dev and test differ a lot** (recall 0.466 vs 0.689): with 6 and 12 answers, one answer full of pronouns moves the score. The intervals overlap and say the same.

## Known limitations and biases

- **RAGTruth minority classes are small:** 114 contradicted and 143 not-enough-info sentences in test, so their per-label intervals are wide. A larger RAGTruth test set may be built later (it would be a new, documented manifest, not a silent change).
- **RAGTruth "supported" includes non-claims** (greetings, meta-statements); see error analysis.
- **FEVER is cleaner than real AI answers:** short, single-fact claims about Wikipedia, written by crowd workers, often with tell-tale negations. Strong FEVER scores do not imply strong RAGTruth scores.
- **FEVER NOT ENOUGH INFO evidence** was retrieved by one specific system, so the evidence for those claims has a particular style, which models can learn to recognise.
- **Possible pre-training exposure:** large models may have seen FEVER or RAGTruth during pre-training; we cannot rule this out and note it with LLM-judge results.
- **Claim extraction gold set is tiny and single-annotator:** 18 answers, labelled by one person, no agreement figure. Its definition of a claim matches the LLM prompt by design.
- **English only.**
- **Latency** is measured on one shared cloud CPU; other hardware will differ.
