# 0017: Custom evaluation harness with results as versioned files

- **Status:** accepted
- **Date:** 2026-12-13
- **Milestone:** M0 (implemented in M1)

## Context
Evaluation is the core of the project. Every reported number must be reproducible: same dataset split, same model versions, same command, recorded hardware, raw outputs kept.

## Decision
A small custom harness in `eval/`: loaders map each dataset to our three labels, fixed dev/test splits are stored as ID lists, metrics (precision, recall, F1, calibration, bootstrap confidence intervals) are plain tested functions, and each run writes `eval/results/<date>_<dataset>_<split>_<verifier>/` containing a `run.json` (command, git commit, model versions, hardware, timing), the metrics, and per-example predictions. `pytest` covers the metric code with hand-computed cases.

## Alternatives considered
| Option | Why rejected |
|---|---|
| MLflow | Needs a tracking server or local store outside git; its UI is useful but our dashboard (M7) reads the same files. |
| Weights & Biases | Hosted, account required, results live outside the repo. |
| Library metrics only (scikit-learn) | We still use scikit-learn where it helps, but bootstrap CIs, calibration bins and the run record are ours and small. |

## Consequences
We own a little more code, all of it tested. Results are reviewable in pull requests and every number in the README links to a results folder.

## How I would explain this in an interview
Each eval run writes a self-describing folder: command, commit, model versions, hardware and per-example predictions, versioned in git. Any number in my README can be traced to that folder and re-run, which matters more to me than a tracking UI.
