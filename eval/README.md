# Evaluation harness

Full methodology and results: [docs/EVALUATION.md](../docs/EVALUATION.md).

| Path | What |
|---|---|
| `prepare_data.py` | Download pinned raw data (checksum-verified) into `data/raw/`; build missing split manifests |
| `run_eval.py` | Evaluate one verifier on one split; writes `results/<date>_<dataset>_<split>_<verifier>/` |
| `tune_word_overlap.py` | Choose the baseline's threshold on the dev splits only |
| `show_errors.py` | Print misclassified examples from a (dev) run for error analysis |
| `results_table.py` | Markdown table of every recorded run |
| `common.py` | Paths, seed and split sizes shared by the scripts |
| `splits/` | Frozen manifests (`*.jsonl`) and their build statistics (`*.meta.json`) |
| `configs/` | Settings tuned on dev, read by `run_eval.py` |
| `results/` | One folder per run: `run.json`, `predictions.jsonl`, `summary.md` |

Rules: tune on dev only; the test split needs `--confirm-test` and is run once per final method; never edit a results folder by hand.
