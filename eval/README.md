# Evaluation harness

Full methodology and results: [docs/EVALUATION.md](../docs/EVALUATION.md).

| Path | What |
|---|---|
| `prepare_data.py` | Download pinned raw data (checksum-verified) into `data/raw/`; build missing split manifests |
| `run_eval.py` | Evaluate one verifier (built by `groundcheck/verifiers/factory.py`) on one split; writes `results/<date>_<dataset>_<split>_<verifier>/` |
| `tune_word_overlap.py` | Choose the baseline's threshold on the dev splits only |
| `tune_nli.py` | Choose the NLI model, precision, reading mode, thresholds and cascade threshold on dev by a fixed rule; writes `configs/nli.json` and a `results/<date>_tuning_nli_dev/` folder |
| `tune_citation.py` | Tune the citation check's support threshold on AttributionBench dev by a fixed rule; writes `configs/citation.json` and `results/<date>_tuning_citation_dev/` |
| `run_citation_eval.py` | Score a verifier on AttributionBench (does the cited text support the claim?); downloads the pinned data on first use; writes `results/<date>_citation_<split>_<verifier>/` |
| `run_credibility_eval.py` | Score the site-type rules on the hand-labelled credibility set; writes `results/<date>_credibility_<split>/` |
| `show_errors.py` | Print misclassified examples from a (dev) run for error analysis |
| `sample_extraction.py` | Draw the 18 answers for the extraction gold set; `--check` confirms `extraction/gold.jsonl` still matches |
| `run_extraction_eval.py` | Score a claim extractor on the gold set; writes `results/<date>_extraction_<split>_<extractor>/` |
| `prepare_retrieval.py` | Download the pinned Wikipedia dump and build the retrieval manifests and page files (`data/derived/`) |
| `run_retrieval_eval.py` | Score a ranker on the retrieval benchmark; writes `results/<date>_retrieval_<split>_<ranker>/` |
| `compare_runs.py` | Paired bootstrap of the difference between two runs on the same split: per-example values (retrieval) or label metrics such as macro-F1 and flag scores (verifiers) |
| `error_analysis.py` | M8: sort the default verifier's missed supported claims on RAGTruth dev into rule-based piles, plus a hand-labelled sample (`error_analysis/ragtruth_dev_sample.json`) |
| `tune_evidence.py` | M8: compare ways of reading evidence (skip punctuation passages, hybrid mode) on dev under a rule committed in advance; writes `configs/evidence.json` |
| `results_table.py` | Markdown table of every recorded run (`--kind extraction` or `--kind retrieval` for those runs) |
| `common.py` | Paths, seed and split sizes shared by the scripts |
| `splits/` | Frozen manifests (`*.jsonl`) and their build statistics (`*.meta.json`) |
| `extraction/` | Hand-labelled claim-extraction gold set, guidelines and licence note |
| `credibility/` | Hand-labelled credibility set (real URLs with site types), guidelines and sampling notes |
| `configs/` | Settings tuned on dev, read by `run_eval.py` |
| `results/` | One folder per run: `run.json`, `predictions.jsonl`, `summary.md` |

Rules: tune on dev only; the test split needs `--confirm-test` and is run once per final method; never edit a results folder by hand.
