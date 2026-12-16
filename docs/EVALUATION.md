# Evaluation

How GroundCheck is measured: datasets, label mapping, splits, metrics, results and their limits. Every number here is generated from a `run.json` in `eval/results/` by `eval/results_table.py`; nothing is typed by hand. The web app's evaluation page shows the test-split numbers, copied from the same files by `eval/build_dashboard.py` (checked by `tests/test_web_data.py`).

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
| AttributionBench (M5) | Claims from generative-search and long-form QA answers with the text they cite, labelled attributable / not attributable by humans; compiled from seven earlier datasets and balanced 50/50 per subset (Li et al., 2024). dev 1,198 and test 1,610 rows (ExpertQA, Stanford-GenSearch, AttributedQA, LFQA); test_ood 1,686 (HAGRID, BEGIN, AttrScore-GenSearch). | [osunlp/AttributionBench](https://huggingface.co/datasets/osunlp/AttributionBench) @ `62569e6` | Apache-2.0 (the underlying datasets have their own terms) | Citation check: does the cited text support the claim? Dev for tuning, test and test_ood once. |

Raw files are downloaded by `eval/prepare_data.py` into the git-ignored `data/raw/` and verified against SHA-256 checksums pinned in `groundcheck/evaluation/sources.py`. Only manifests (ids, spans, labels) and results are committed. Example claims quoted below from FEVER are Wikipedia-derived text under CC BY-SA 3.0.

AttributionBench (M5) is downloaded on first use by `eval/run_citation_eval.py`, pinned the same way. The hand-labelled source-credibility set (M5) is committed in `eval/credibility/`: real URLs with site-type labels, no page text.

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

Hardware for all runs below: Intel Xeon @ 2.30GHz, 4 logical CPUs, Python 3.12 (recorded in each `run.json`). Baseline latency is shown only for completeness; they do almost no work. NLI latency includes evidence selection (on RAGTruth most of it is the re-ranker) and was measured with models already downloaded.

### Test

| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy | ECE | Latency/claim (mean) | Cost/1k claims | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fever | test | majority | 2000 | 0.167 [0.159, 0.174] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.334 [0.313, 0.353] | 0.666 [0.647, 0.687] | 0.00 ms | $0.00 | [2026-12-13_fever_test_majority](../eval/results/2026-12-13_fever_test_majority/summary.md) |
| fever | test | word_overlap | 2000 | 0.332 [0.316, 0.350] | 0.908 [0.878, 0.934] | 0.259 [0.235, 0.282] | 0.432 [0.410, 0.455] | 0.289 [0.268, 0.309] | 0.01 ms | $0.00 | [2026-12-13_fever_test_word_overlap](../eval/results/2026-12-13_fever_test_word_overlap/summary.md) |
| ragtruth | test | majority | 2976 | 0.318 [0.316, 0.320] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.914 [0.900, 0.926] | 0.086 [0.074, 0.100] | 0.00 ms | $0.00 | [2026-12-13_ragtruth_test_majority](../eval/results/2026-12-13_ragtruth_test_majority/summary.md) |
| ragtruth | test | word_overlap | 2976 | 0.333 [0.318, 0.348] | 0.156 [0.130, 0.185] | 0.514 [0.448, 0.580] | 0.703 [0.676, 0.729] | 0.111 [0.088, 0.134] | 0.08 ms | $0.00 | [2026-12-13_ragtruth_test_word_overlap](../eval/results/2026-12-13_ragtruth_test_word_overlap/summary.md) |
| fever | test | nli-base | 2000 | 0.697 [0.676, 0.717] | 0.957 [0.945, 0.968] | 0.824 [0.803, 0.844] | 0.713 [0.693, 0.733] | 0.241 [0.222, 0.262] | 49.11 ms | $0.00 | [2026-12-15_fever_test_nli-base](../eval/results/2026-12-15_fever_test_nli-base/summary.md) |
| fever | test | nli-small | 2000 | 0.684 [0.664, 0.706] | 0.962 [0.950, 0.973] | 0.838 [0.818, 0.859] | 0.703 [0.684, 0.725] | 0.247 [0.228, 0.268] | 23.51 ms | $0.00 | [2026-12-15_fever_test_nli-small](../eval/results/2026-12-15_fever_test_nli-small/summary.md) |
| fever | test | nli-xsmall | 2000 | 0.746 [0.725, 0.764] | 0.962 [0.951, 0.972] | 0.873 [0.856, 0.893] | 0.753 [0.734, 0.773] | 0.195 [0.177, 0.214] | 23.14 ms | $0.00 | [2026-12-15_fever_test_nli-xsmall](../eval/results/2026-12-15_fever_test_nli-xsmall/summary.md) |
| ragtruth | test | nli-base | 2976 | 0.335 [0.317, 0.352] | 0.155 [0.128, 0.180] | 0.603 [0.537, 0.668] | 0.660 [0.637, 0.681] | 0.339 [0.318, 0.360] | 237.22 ms | $0.00 | [2026-12-15_ragtruth_test_nli-base](../eval/results/2026-12-15_ragtruth_test_nli-base/summary.md) |
| ragtruth | test | nli-small | 2976 | 0.313 [0.296, 0.333] | 0.145 [0.124, 0.168] | 0.755 [0.696, 0.811] | 0.568 [0.547, 0.590] | 0.479 [0.460, 0.500] | 192.24 ms | $0.00 | [2026-12-15_ragtruth_test_nli-small](../eval/results/2026-12-15_ragtruth_test_nli-small/summary.md) |
| ragtruth | test | nli-xsmall | 2976 | 0.321 [0.299, 0.347] | 0.144 [0.123, 0.166] | 0.798 [0.747, 0.849] | 0.546 [0.523, 0.568] | 0.527 [0.506, 0.550] | 184.31 ms | $0.00 | [2026-12-15_ragtruth_test_nli-xsmall](../eval/results/2026-12-15_ragtruth_test_nli-xsmall/summary.md) |
| fever | test | nli-xsmall-hybrid | 2000 | 0.746 [0.725, 0.764] | 0.962 [0.951, 0.972] | 0.872 [0.854, 0.891] | 0.753 [0.734, 0.773] | 0.194 [0.177, 0.214] | 51.00 ms | $0.00 | [2026-12-16_fever_test_nli-xsmall-hybrid](../eval/results/2026-12-16_fever_test_nli-xsmall-hybrid/summary.md) |
| ragtruth | test | nli-xsmall-hybrid | 2976 | 0.347 [0.324, 0.373] | 0.162 [0.139, 0.186] | 0.763 [0.707, 0.819] | 0.614 [0.590, 0.636] | 0.452 [0.427, 0.477] | 285.24 ms | $0.00 | [2026-12-16_ragtruth_test_nli-xsmall-hybrid](../eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid/summary.md) |

### Dev

| Dataset | Split | Verifier | n | Macro-F1 | Flag precision | Flag recall | Accuracy | ECE | Latency/claim (mean) | Cost/1k claims | Run |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fever | dev | majority | 1000 | 0.167 [0.156, 0.178] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.334 [0.305, 0.363] | 0.666 [0.637, 0.695] | 0.00 ms | $0.00 | [2026-12-13_fever_dev_majority](../eval/results/2026-12-13_fever_dev_majority/summary.md) |
| fever | dev | word_overlap | 1000 | 0.349 [0.326, 0.370] | 0.918 [0.873, 0.954] | 0.269 [0.239, 0.303] | 0.447 [0.417, 0.477] | 0.280 [0.251, 0.308] | 0.02 ms | $0.00 | [2026-12-13_fever_dev_word_overlap](../eval/results/2026-12-13_fever_dev_word_overlap/summary.md) |
| ragtruth | dev | majority | 991 | 0.311 [0.306, 0.316] | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0.877 [0.848, 0.904] | 0.123 [0.096, 0.152] | 0.00 ms | $0.00 | [2026-12-13_ragtruth_dev_majority](../eval/results/2026-12-13_ragtruth_dev_majority/summary.md) |
| ragtruth | dev | word_overlap | 991 | 0.355 [0.330, 0.381] | 0.244 [0.195, 0.297] | 0.598 [0.497, 0.692] | 0.693 [0.643, 0.740] | 0.126 [0.087, 0.169] | 0.08 ms | $0.00 | [2026-12-13_ragtruth_dev_word_overlap](../eval/results/2026-12-13_ragtruth_dev_word_overlap/summary.md) |
| fever | dev | nli-base | 1000 | 0.724 [0.698, 0.753] | 0.964 [0.948, 0.978] | 0.835 [0.805, 0.863] | 0.741 [0.714, 0.768] | 0.230 [0.206, 0.256] | 48.98 ms | $0.00 | [2026-12-15_fever_dev_nli-base](../eval/results/2026-12-15_fever_dev_nli-base/summary.md) |
| fever | dev | nli-small | 1000 | 0.696 [0.666, 0.721] | 0.961 [0.944, 0.976] | 0.860 [0.835, 0.886] | 0.713 [0.683, 0.740] | 0.246 [0.222, 0.276] | 22.78 ms | $0.00 | [2026-12-15_fever_dev_nli-small](../eval/results/2026-12-15_fever_dev_nli-small/summary.md) |
| fever | dev | nli-xsmall | 1000 | 0.744 [0.717, 0.771] | 0.964 [0.949, 0.978] | 0.889 [0.865, 0.914] | 0.754 [0.727, 0.781] | 0.199 [0.177, 0.229] | 22.37 ms | $0.00 | [2026-12-15_fever_dev_nli-xsmall](../eval/results/2026-12-15_fever_dev_nli-xsmall/summary.md) |
| ragtruth | dev | nli-base | 991 | 0.353 [0.323, 0.382] | 0.215 [0.169, 0.263] | 0.664 [0.582, 0.739] | 0.627 [0.582, 0.671] | 0.387 [0.344, 0.430] | 234.02 ms | $0.00 | [2026-12-15_ragtruth_dev_nli-base](../eval/results/2026-12-15_ragtruth_dev_nli-base/summary.md) |
| ragtruth | dev | nli-small | 991 | 0.337 [0.305, 0.372] | 0.214 [0.171, 0.261] | 0.836 [0.779, 0.887] | 0.557 [0.516, 0.595] | 0.499 [0.463, 0.537] | 192.58 ms | $0.00 | [2026-12-15_ragtruth_dev_nli-small](../eval/results/2026-12-15_ragtruth_dev_nli-small/summary.md) |
| ragtruth | dev | nli-xsmall | 991 | 0.317 [0.283, 0.354] | 0.185 [0.146, 0.225] | 0.787 [0.705, 0.862] | 0.509 [0.471, 0.544] | 0.548 [0.516, 0.582] | 180.35 ms | $0.00 | [2026-12-15_ragtruth_dev_nli-xsmall](../eval/results/2026-12-15_ragtruth_dev_nli-xsmall/summary.md) |
Traceback (most recent call last):
  File "/home/user/groundcheck/eval/results_table.py", line 108, in <module>
    main()
  File "/home/user/groundcheck/eval/results_table.py", line 95, in main
    m = run["metrics"]
        ~~~^^^^^^^^^^^
KeyError: 'metrics'

NLI settings were chosen on the two dev splits by `eval/tune_nli.py` ([ADR 0027](adr/0027-default-verifier-and-cascade.md)); each variant was then run once on test. The word-overlap threshold (0.45) was chosen on the two dev splits (best mean macro-F1 over thresholds 0.05–0.95); the grid is in `eval/configs/word_overlap.json`.

### What the baselines show

- **Accuracy is misleading on RAGTruth.** Always answering "supported" scores 0.914 accuracy on RAGTruth test while catching no problems (flag recall 0.000). Word overlap has lower accuracy (0.703) but catches about half the problems.
- **ECE is not usefulness.** The majority baseline has a lower ECE than word overlap on RAGTruth (0.086 vs 0.111) because most sentences really are supported. Calibration must be read together with macro-F1 and flag recall.
- **Word overlap cannot detect contradictions:** `contradicted` F1 is 0.000 everywhere, by construction.
- **Flag precision and recall swing with the base rate.** On FEVER (two thirds of claims need a flag) word overlap's flags are mostly right but it misses most problems; on RAGTruth (under 10% need a flag) most of its flags are false alarms.
- These baselines set the floor for M2–M4: test macro-F1 0.332 on FEVER and 0.333 on RAGTruth.

### What the NLI verifier shows (M4)

Method, model choice and evidence: [ADR 0027](adr/0027-default-verifier-and-cascade.md). Each claim's evidence is cut into sentences and the top 5 (by `bm25-rerank`) are joined into one premise for the NLI model.

```mermaid
flowchart LR
    D["dev splits<br/>FEVER 1,000 · RAGTruth 991"] --> T["tune_nli.py<br/>12 configs × 361 threshold pairs<br/>rule fixed in advance"]
    T --> C["eval/configs/nli.json<br/>nli-xsmall · nli-small · nli-base"]
    C --> R1["run_eval.py on dev<br/>(reproduces tuning numbers)"]
    C --> R2["run_eval.py on test<br/>once per variant"]
```

- **FEVER: macro-F1 0.746 [0.725, 0.764] on test**, up from 0.332 for word overlap, and contradictions are now found (contradicted F1 0.744). Flag precision is 0.962: a flagged FEVER claim almost always deserved it.
- **RAGTruth: 0.321 [0.299, 0.347] on test, not better than word overlap (0.333 [0.318, 0.348]).** NLI catches more problems (flag recall 0.798 vs 0.514) but raises far more false alarms: 1,221 of 2,719 supported sentences are flagged, so flag precision is 0.144. The model rarely gives high entailment to correct answer sentences (median P(entailment) 0.059 for supported RAGTruth dev sentences), which drives the support threshold to the bottom of the grid (0.05).
- **Calibration is poor on RAGTruth** (ECE 0.527), so "confidence" must not be shown to users as a probability yet.
- **Bigger is not clearly better.** On test, `nli-base` has the best RAGTruth score (0.335) but a lower FEVER score (0.697) than `nli-xsmall`; the intervals overlap on RAGTruth. Quantization to int8 cost at most 0.009 mean macro-F1 on dev.
- **Dev and test agree** for every variant within their intervals; the dev runs reproduce the tuning script's numbers exactly (e.g. FEVER dev 0.744, RAGTruth dev 0.317 for `nli-xsmall`).
- **Where RAGTruth goes wrong (dev, first look; the full analysis is in the M8 section below):** data-to-text answers written from JSON business data are hardest. Only 38% of their supported sentences reach P(entailment) ≥ 0.05, against 58% for QA and 62% for summaries.

**Cascade.** On dev, escalating claims with NLI confidence below 0.85 would send 23.4% of claims to the LLM judge. But NLI is *more* accurate on those claims (0.714) than on the ones it keeps (0.607), so this confidence does not single out NLI's errors. The LLM judge and the cascade are **not measured yet** (paid calls need approval, ADR 0013) and are off by default.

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

## Error analysis and a targeted change (M8, dev; test once)

Decision and full numbers: [ADR 0034](adr/0034-evidence-reading-after-error-analysis.md).

```mermaid
flowchart LR
    A["error_analysis.py<br/>424 missed supported claims<br/>(RAGTruth dev)"] --> B["rule-based piles<br/>44 one passage enough<br/>93 punctuation passages<br/>287 other (30 hand-labelled)"]
    B --> C["two changes<br/>skip_wordless · hybrid mode"]
    C --> D["tune_evidence.py<br/>rule committed first<br/>4 candidates, 4 gates"]
    D -->|"no candidate passes<br/>(hybrid: latency gate)"| E["default unchanged<br/>hybrid ships opt-in"]
    E --> F["test split once<br/>paired comparison"]
```

**What the analysis found** ([run](../eval/results/2026-12-16_error_analysis_ragtruth_dev/summary.md)). On RAGTruth dev, 424 of 869 supported claims are not predicted supported:
- **44 (10%) are "diluted".** One selected passage entails the claim on its own (P ≥ 0.5) but the joined premise does not.
- **93 (22%, all Data2txt) have punctuation passages:** at least half of their five passages are JSON punctuation (`{`, `},`).
- **The rest (287)** was sampled and labelled by hand (30 claims, the developer's judgement). The most common pattern is a claim that needs two or more passages (10 of 30). Then come meta-statements such as "Unable to answer based on given passages" (5), facts held in JSON fields (4) and summaries or judgements (4).

**What was tried** ([dev selection run](../eval/results/2026-12-16_tuning_evidence_dev_rerun/summary.md); the first run is kept next to it):

| Candidate | FEVER dev F1 | RAGTruth dev F1 | RAGTruth F1 gain [95% CI] | Model ms / claim | Result |
|---|---|---|---|---|---|
| baseline (default) | 0.744 | 0.317 | – | 30 | – |
| skip punctuation passages | 0.727 | 0.328 | +0.011 [−0.017, +0.039] | 30 | fails: no clear gain, FEVER drops |
| hybrid reading | 0.744 | 0.353 | +0.036 [+0.025, +0.047] | 98 | fails the latency gate (limit 90 ms) |
| hybrid + skip | 0.728 | 0.364 | +0.047 [+0.017, +0.076] | 91 | fails: FEVER drops, latency |

No candidate passed the rule fixed in advance, so the default is unchanged. Hybrid became an opt-in variant (`nli-xsmall-hybrid`) and was run on test once.

**Before/after on test** ([paired comparison](../eval/results/2026-12-16_comparison_test_hybrid_vs_default/summary.md)):
- **RAGTruth macro-F1:** 0.321 → 0.347, gain +0.026 [+0.021, +0.031].
- **RAGTruth flags:** precision 0.144 → 0.162; recall 0.798 → 0.763 (−0.035 [−0.060, −0.012]); flag F1 +0.023.
- **RAGTruth ECE:** 0.527 → 0.452.
- **FEVER:** unchanged (0.746).
- **Mean latency per claim:** 23 → 51 ms on FEVER and 184 → 285 ms on RAGTruth.

The dev gain held on test, but it is small. Hybrid's RAGTruth interval still overlaps word overlap's (0.333 [0.318, 0.348]). Most errors (multi-passage claims, meta-statements, JSON sources) are untouched.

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

## Retrieval (M3)

Retrieval is scored on its own, before any verifier sees a passage: given a claim and a small pool of sources, does the evidence sentence come back in the top 5? Method: [ADR 0024](adr/0024-retrieval-benchmark.md). Default chosen from these runs: [ADR 0026](adr/0026-default-retrieval-configuration.md).

**Benchmark (`fever_retrieval`).** Each query is a FEVER claim labelled SUPPORTS or REFUTES. Its pool is the Wikipedia intro of every page its gold evidence cites, plus 4 random distractor pages (seeded). Pages come from the BEIR copy of the FEVER Wikipedia dump, pinned by revision and SHA-256. Pools are split into one passage per sentence (chunking with exact spans), the page title is prepended for searching only. Dev: 666 queries over 461 pages; test: 1332 queries over 695 pages; 82 and 151 queries need more than one sentence. No query was dropped.

| Dataset | What it is | Source (pinned) | Licence | How we use it |
|---|---|---|---|---|
| BEIR FEVER corpus | The full 5.4M-page Wikipedia intro dump used by FEVER, as packaged by BEIR (Thakur et al., 2021) | [BeIR/fever](https://huggingface.co/datasets/BeIR/fever) @ `426aea4` | CC BY-SA 4.0 (BEIR); Wikipedia text CC BY-SA 3.0 | Page text for the retrieval pools. Only page ids and sentence spans are committed. |

```mermaid
flowchart LR
    F["FEVER claim<br/>(SUPPORTS / REFUTES)"] --> Q[query]
    E["gold evidence pages"] --> P["pool: gold pages<br/>+ 4 random pages"]
    P --> C["one passage per sentence<br/>(title used for search)"]
    Q --> R["ranker.rank(queries, passages)"]
    C --> R
    R --> K["top 10 passage ids"]
    K --> M["hit@k · evidence recall@k · MRR@10<br/>latency per request<br/>bootstrap over claim groups"]
```

| Metric | Question it answers |
|---|---|
| Hit@k (headline: hit@5) | Is at least one complete gold evidence set in the top k? For multi-sentence evidence, every sentence of a set must be there. |
| Evidence recall@k | What share of gold sentences is in the top k? Partial credit for multi-sentence evidence. |
| MRR@10 | How high is the first gold sentence? 1 if first, 0.5 if second, 0 if outside the top 10. |
| Latency per request | Wall time for one `rank()` call (index build + scoring) for one claim on CPU. |

Rankers (all CPU, ONNX Runtime, no PyTorch, [ADR 0025](adr/0025-onnx-runtime-instead-of-pytorch.md)):

| Name | What it does |
|---|---|
| `bm25` | Keyword search with bm25s (k1 = 1.5, b = 0.75) |
| `dense-minilm` / `dense-bge` / `dense-bge-instruct` | Embedding search with all-MiniLM-L6-v2 or bge-small-en-v1.5 (with and without the query instruction) |
| `hybrid` | BM25 and `dense-bge` fused by reciprocal rank fusion (k = 60, depth 50) |
| `bm25-rerank` / `hybrid-rerank` | Top 20 from BM25 or hybrid, re-ordered by the ms-marco-MiniLM-L6-v2 cross-encoder |

Run with `uv run python eval/run_retrieval_eval.py --ranker bm25-rerank --split dev` (test needs `--confirm-test`). Compare two runs with `uv run python eval/compare_runs.py <run_a> <run_b>` (paired bootstrap of the per-query difference).

### Dev (choices made here)

| Split | Ranker | Queries | Hit@1 | Hit@5 | Hit@10 | Evidence recall@5 | MRR@10 | Latency/request (mean, p95) | Run |
|---|---|---|---|---|---|---|---|---|---|
| dev | bm25 | 666 | 0.721 [0.689, 0.755] | 0.941 [0.923, 0.961] | 0.973 [0.959, 0.985] | 0.913 [0.893, 0.932] | 0.809 [0.787, 0.834] | 2 / 3 ms | [2026-12-13_retrieval_dev_bm25](../eval/results/2026-12-13_retrieval_dev_bm25/summary.md) |
| dev | bm25-rerank | 666 | 0.835 [0.805, 0.865] | 0.976 [0.964, 0.986] | 0.988 [0.979, 0.995] | 0.943 [0.927, 0.957] | 0.894 [0.874, 0.915] | 114 / 187 ms | [2026-12-13_retrieval_dev_bm25-rerank](../eval/results/2026-12-13_retrieval_dev_bm25-rerank/summary.md) |
| dev | dense-bge | 666 | 0.697 [0.664, 0.731] | 0.962 [0.947, 0.977] | 0.989 [0.982, 0.995] | 0.927 [0.910, 0.943] | 0.807 [0.784, 0.830] | 377 / 674 ms | [2026-12-13_retrieval_dev_dense-bge](../eval/results/2026-12-13_retrieval_dev_dense-bge/summary.md) |
| dev | dense-bge-instruct | 666 | 0.733 [0.700, 0.764] | 0.956 [0.941, 0.972] | 0.988 [0.979, 0.995] | 0.926 [0.909, 0.944] | 0.831 [0.810, 0.853] | 402 / 714 ms | [2026-12-13_retrieval_dev_dense-bge-instruct](../eval/results/2026-12-13_retrieval_dev_dense-bge-instruct/summary.md) |
| dev | dense-minilm | 666 | 0.668 [0.635, 0.703] | 0.943 [0.925, 0.961] | 0.989 [0.982, 0.995] | 0.908 [0.889, 0.927] | 0.780 [0.757, 0.804] | 193 / 320 ms | [2026-12-13_retrieval_dev_dense-minilm](../eval/results/2026-12-13_retrieval_dev_dense-minilm/summary.md) |
| dev | hybrid | 666 | 0.739 [0.704, 0.773] | 0.952 [0.935, 0.968] | 0.988 [0.979, 0.995] | 0.922 [0.904, 0.940] | 0.830 [0.807, 0.854] | 376 / 641 ms | [2026-12-13_retrieval_dev_hybrid](../eval/results/2026-12-13_retrieval_dev_hybrid/summary.md) |
| dev | hybrid-rerank | 666 | 0.838 [0.808, 0.868] | 0.979 [0.968, 0.989] | 0.991 [0.983, 0.997] | 0.946 [0.931, 0.959] | 0.897 [0.878, 0.917] | 513 / 792 ms | [2026-12-13_retrieval_dev_hybrid-rerank](../eval/results/2026-12-13_retrieval_dev_hybrid-rerank/summary.md) |

### Test (run once per ranker, after the default was fixed on dev)

| Split | Ranker | Queries | Hit@1 | Hit@5 | Hit@10 | Evidence recall@5 | MRR@10 | Latency/request (mean, p95) | Run |
|---|---|---|---|---|---|---|---|---|---|
| test | bm25 | 1332 | 0.701 [0.676, 0.726] | 0.930 [0.915, 0.944] | 0.975 [0.967, 0.984] | 0.898 [0.883, 0.913] | 0.798 [0.779, 0.816] | 2 / 3 ms | [2026-12-13_retrieval_test_bm25](../eval/results/2026-12-13_retrieval_test_bm25/summary.md) |
| test | bm25-rerank | 1332 | 0.806 [0.784, 0.828] | 0.965 [0.956, 0.974] | 0.993 [0.989, 0.997] | 0.931 [0.919, 0.943] | 0.877 [0.862, 0.891] | 125 / 195 ms | [2026-12-13_retrieval_test_bm25-rerank](../eval/results/2026-12-13_retrieval_test_bm25-rerank/summary.md) |
| test | dense-bge | 1332 | 0.665 [0.640, 0.691] | 0.947 [0.934, 0.959] | 0.987 [0.980, 0.993] | 0.909 [0.895, 0.922] | 0.785 [0.767, 0.802] | 408 / 658 ms | [2026-12-13_retrieval_test_dense-bge](../eval/results/2026-12-13_retrieval_test_dense-bge/summary.md) |
| test | dense-bge-instruct | 1332 | 0.729 [0.706, 0.754] | 0.955 [0.944, 0.966] | 0.991 [0.986, 0.995] | 0.921 [0.908, 0.934] | 0.827 [0.812, 0.844] | 402 / 642 ms | [2026-12-13_retrieval_test_dense-bge-instruct](../eval/results/2026-12-13_retrieval_test_dense-bge-instruct/summary.md) |
| test | dense-minilm | 1332 | 0.655 [0.630, 0.679] | 0.938 [0.926, 0.951] | 0.992 [0.988, 0.997] | 0.899 [0.885, 0.914] | 0.777 [0.761, 0.794] | 219 / 358 ms | [2026-12-13_retrieval_test_dense-minilm](../eval/results/2026-12-13_retrieval_test_dense-minilm/summary.md) |
| test | hybrid | 1332 | 0.724 [0.700, 0.749] | 0.947 [0.935, 0.960] | 0.988 [0.982, 0.993] | 0.918 [0.904, 0.932] | 0.820 [0.803, 0.836] | 387 / 614 ms | [2026-12-13_retrieval_test_hybrid](../eval/results/2026-12-13_retrieval_test_hybrid/summary.md) |
| test | hybrid-rerank | 1332 | 0.807 [0.785, 0.828] | 0.967 [0.957, 0.976] | 0.995 [0.991, 0.998] | 0.933 [0.922, 0.945] | 0.878 [0.863, 0.892] | 577 / 868 ms | [2026-12-13_retrieval_test_hybrid-rerank](../eval/results/2026-12-13_retrieval_test_hybrid-rerank/summary.md) |

Paired comparisons of hit@5 (difference, 95% CI):

| Comparison | Dev | Test | Reading |
|---|---|---|---|
| `hybrid-rerank` − `bm25-rerank` | +0.003 [+0.000, +0.008] | +0.002 [+0.000, +0.004] | tied: the interval includes 0 (2 of 666 dev queries differ) |
| `bm25-rerank` − `bm25` | +0.035 [+0.018, +0.051] | +0.035 [+0.021, +0.049] | the re-ranker helps; significant on both splits |

Hardware: Intel Xeon @ 2.30GHz, 4 logical CPUs, models already downloaded.

What the numbers show:
- **The cross-encoder is the one change that clearly helps.** It lifts hit@1 from 0.701 to 0.806 on test and hit@5 by 3.5 points, for about 120 ms per claim.
- **BM25 alone is strong here.** FEVER claims were written by people reading the page, so they reuse its words; BM25 at 2 ms is within 2.5 points of every embedding model at hit@5 on test. This is a property of the benchmark, not a general result (see limitations).
- **Embeddings and hybrid add little on top of the re-ranker** and cost 3–5× the latency, so the default is `bm25-rerank` ([ADR 0026](adr/0026-default-retrieval-configuration.md)). Hybrid stays in the code for answers that paraphrase their sources.
- **The bge query instruction** helps hit@1 and MRR but not hit@5, so hybrid uses plain `dense-bge`, chosen on dev.
- **Dev and test tell the same story:** the two re-rankers lead, BM25 alone is lowest at hit@5, and the paired differences have the same sign and size.

Limitations of this benchmark:
- **Lexical bias:** FEVER claims share words with their evidence, which favours BM25. Real AI answers paraphrase more; retrieval quality on them is not measured yet.
- **Easy distractors:** the 4 extra pages are random, not hard negatives, so the pool is small (the gold pages plus 4) and mostly off-topic. Hit@5 near 0.97 would drop with near-duplicate sources.
- **Wikipedia intros only, English only.**
- **Latency** is for one claim per request; an answer with many claims costs more, and the first request also loads the models.

## Citation check (M5)

**Question.** When an answer cites a source for a sentence, does *that* source support it? The product checks each claim against each source separately and gives one of five statuses (`correct`, `wrong_source`, `unsupported`, `uncited_supported`, `uncited_unsupported`), plus answer-level citation precision and recall ([ADR 0028](adr/0028-citation-check.md)). Here we measure the step everything rests on: given a claim and the text it cites, does the verifier say "supports" when human annotators did?

**Data.** AttributionBench (see Datasets). Every subset is balanced 50/50, so accuracy is meaningful and the true citation precision is 0.500 by construction. Claims about the same question are resampled together (group bootstrap). Verifier labels collapse to supports (supported) / does not support (contradicted or not enough info).

**Tuning (dev only, rule committed first).** Support threshold for the default NLI model, grid 0.05–0.95, contradiction fixed at 0.95; change only for a gain of at least 0.01 macro-F1. Best was 0.05 (0.665), the existing default, so nothing changed ([tuning run](../eval/results/2026-12-16_tuning_citation_dev/summary.md)). The best value is at the edge of the grid; the grid was not widened afterwards.

**Results** (macro-F1 of supports / does not, 95% bootstrap CI; test and test_ood run once each):

| Verifier | dev (1,198) | test (1,610) | test_ood (1,686) | Flag precision, test | Flag recall, test | Estimated citation precision, test (human 0.500) | Latency per citation |
|---|---|---|---|---|---|---|---|
| word overlap | 0.620 [0.585, 0.654] | 0.636 [0.608, 0.663] | 0.788 [0.763, 0.811] | 0.705 | 0.496 | 0.648 [0.616, 0.681] | 0.1 ms |
| nli-xsmall (default) | 0.665 [0.634, 0.693] | 0.668 [0.640, 0.695] | 0.752 [0.729, 0.774] | 0.639 | 0.796 | 0.377 [0.348, 0.406] | 118 ms |
| nli-base | 0.681 [0.648, 0.714] | 0.654 [0.624, 0.682] | 0.760 [0.738, 0.783] | 0.681 | 0.584 | 0.571 [0.540, 0.603] | 168 ms |

"Flag" = the citation does not support the claim. Runs: `eval/results/2026-12-16_citation_*`. Word overlap uses its M1 threshold (0.45, tuned on FEVER/RAGTruth dev), not re-tuned here.

Macro-F1 on test by source dataset:

| Verifier | AttributedQA (230) | ExpertQA (612) | LFQA (168) | Stanford-GenSearch (600) |
|---|---|---|---|---|
| word overlap | 0.565 | 0.568 | 0.777 | 0.682 |
| nli-xsmall | 0.804 | 0.537 | 0.753 | 0.714 |
| nli-base | 0.798 | 0.532 | 0.714 | 0.700 |

### What the citation results show

- **Modest gain in distribution.** NLI xsmall beats word overlap on test by 0.03 macro-F1 (intervals overlap). About two in three citations are judged as humans judged them.
- **No gain out of distribution.** On test_ood (HAGRID, BEGIN, AttrScore-GenSearch) word overlap is best (0.788 vs 0.752). A likely reason, not yet checked, is that those references are short and repeat the claim's wording. M8's error analysis covered RAGTruth only, so this is still unchecked.
- **The default under-accepts citations.** It estimates citation precision at 0.377 where humans say 0.500 (and flags 80% of the bad citations, catching most problems at the cost of false alarms). An answer-level citation precision from the product is therefore an estimate with a known downward bias, and the UI must say so.
- **Expert long-form answers are hard for everything** (ExpertQA about 0.53–0.57).
- **nli-base was best on dev but not on test.** The default was not changed after seeing test.
- **Not measured yet:** the five statuses and citation recall end to end on whole answers (AttributionBench gives one claim and its cited text per row, not multi-source answers), and the LLM judge on citations (paid calls not approved).

## Source credibility (M5)

Full description, weights and disclaimer: [docs/CREDIBILITY.md](CREDIBILITY.md); decision: [ADR 0029](adr/0029-explainable-credibility-score.md).

**What is measured.** The site-type rules (the largest part of the score) on a hand-labelled set of real URLs taken from AttributionBench references (`eval/credibility/`). Dev (70 URLs) was used to adjust the rules; the rules were committed; only then was the test sample (60 URLs, from hosts never looked at before) drawn, labelled and scored once.

| Metric | Dev (70, used for rule changes) | Test (60, once) |
|---|---|---|
| Accuracy (site type) | 0.886 [0.800, 0.957] | 0.783 [0.683, 0.883] |
| Coverage: a type other than "other" is named | 0.429 [0.314, 0.543] | 0.233 [0.133, 0.350] |
| Precision when a type is named | 1.000 | 1.000 (14 of 14) |
| Level accuracy (URL only) | 0.900 [0.828, 0.971] | 0.850 [0.767, 0.933] |
| Macro-F1 over gold types | 0.898 [0.767, 0.960] | 0.580 [0.398, 0.805] |

Runs: [dev](../eval/results/2026-12-16_credibility_dev/summary.md), [test](../eval/results/2026-12-16_credibility_test/summary.md).

**Reading.** The rules are precise but say nothing about most sites: on test every misclassification was a real type falling to "other" (news 4, blog 4, academic 2, official 1, encyclopedia 1, social media 1). "Other" costs a source nothing in the score, so this failure mode is conservative, but it gives listed sites an advantage over unlisted ones.

**Not measured yet:** satire detection on real pages (no satire site in the sample), satire cues, byline and date detection on real page text, the agreement signal, and a second labeller's agreement.

## Known limitations and biases

- **RAGTruth minority classes are small:** 114 contradicted and 143 not-enough-info sentences in test, so their per-label intervals are wide. A larger RAGTruth test set may be built later (it would be a new, documented manifest, not a silent change).
- **RAGTruth "supported" includes non-claims** (greetings, meta-statements); see error analysis.
- **FEVER is cleaner than real AI answers:** short, single-fact claims about Wikipedia, written by crowd workers, often with tell-tale negations. Strong FEVER scores do not imply strong RAGTruth scores.
- **FEVER NOT ENOUGH INFO evidence** was retrieved by one specific system, so the evidence for those claims has a particular style, which models can learn to recognise.
- **Possible pre-training exposure:** large models may have seen FEVER or RAGTruth during pre-training; we cannot rule this out and note it with LLM-judge results.
- **Claim extraction gold set is tiny and single-annotator:** 18 answers, labelled by one person, no agreement figure. Its definition of a claim matches the LLM prompt by design.
- **Retrieval benchmark favours keyword search:** FEVER claims reuse their evidence's words and the distractor pages are random (see Retrieval above).
- **NLI thresholds were tuned on small dev sets** (58 contradicted and 64 not-enough-info RAGTruth dev sentences); they sit at the edges of the grid, a sign that the model's probabilities do not fit these data well.
- **Citation benchmark scope:** AttributionBench checks one claim against the text it cites. It does not test multi-source answers, wrong-source detection or citation recall end to end. Its subsets are balanced 50/50, unlike real answers, so estimated citation precision on real answers may be biased differently.
- **Citation threshold at the grid edge:** the tuned support threshold (0.05) is the lowest value tried.
- **Credibility scoring biases:** site-type points reward the *kind* of publisher, not the page; the curated lists favour large English-language and Western institutions; most local news, non-English and small publishers fall to "other"; the news and academic lists were written by the developer; the satire list is OpenSources' 2017 judgement; public bodies on ordinary domains are missed; the date-archive rule can call an unlisted news site a blog. Agreement counts sites, but sites often copy the same wire story. Full list in [CREDIBILITY.md](CREDIBILITY.md#limitations-and-biases).
- **The product's claim verdict differs from the benchmarked one:** benchmarks feed the verifier all evidence at once; the API verifies each source alone and combines the results (ADR 0030), so a claim that needs two sources together can be missed. The difference is not measured yet.
- **Credibility evaluation is small and circular:** 60 test URLs, one labeller who also wrote the rule lists (test sample drawn after the rules were frozen), no satire sites in the sample.
- **English only.**
- **Latency** is measured on one shared cloud CPU; other hardware will differ.
