# Test split: nli-xsmall-hybrid (A) vs nli-xsmall (B), paired group bootstrap

Commit `3a51c61`. Produced by the commands shown; 1,000 resamples, seed 0, groups as in each run.

## fever / macro_f1

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_fever_test_nli-xsmall-hybrid eval/results/2026-12-15_fever_test_nli-xsmall --metric macro_f1
macro_f1: A = 0.746, B = 0.746
A - B = -0.0000 [95% CI -0.0001, +0.0000]
A better on 0 examples, B better on 0
tied (interval includes 0)
```

## fever / accuracy

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_fever_test_nli-xsmall-hybrid eval/results/2026-12-15_fever_test_nli-xsmall --metric accuracy
accuracy: A = 0.753, B = 0.753
A - B = +0.0000 [95% CI +0.0000, +0.0000]
A better on 0 examples, B better on 0
tied (interval includes 0)
```

## fever / flag_precision

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_fever_test_nli-xsmall-hybrid eval/results/2026-12-15_fever_test_nli-xsmall --metric flag_precision
flag_precision: A = 0.962, B = 0.962
A - B = -0.0001 [95% CI -0.0002, +0.0000]
A better on 0 examples, B better on 0
tied (interval includes 0)
```

## fever / flag_recall

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_fever_test_nli-xsmall-hybrid eval/results/2026-12-15_fever_test_nli-xsmall --metric flag_recall
flag_recall: A = 0.872, B = 0.873
A - B = -0.0015 [95% CI -0.0038, +0.0000]
A better on 0 examples, B better on 0
tied (interval includes 0)
```

## fever / flag_f1

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_fever_test_nli-xsmall-hybrid eval/results/2026-12-15_fever_test_nli-xsmall --metric flag_f1
flag_f1: A = 0.915, B = 0.915
A - B = -0.0009 [95% CI -0.0022, +0.0000]
A better on 0 examples, B better on 0
tied (interval includes 0)
```

## ragtruth / macro_f1

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid eval/results/2026-12-15_ragtruth_test_nli-xsmall --metric macro_f1
macro_f1: A = 0.347, B = 0.321
A - B = +0.0260 [95% CI +0.0208, +0.0313]
A better on 205 examples, B better on 5
difference is significant at 95%
```

## ragtruth / accuracy

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid eval/results/2026-12-15_ragtruth_test_nli-xsmall --metric accuracy
accuracy: A = 0.614, B = 0.546
A - B = +0.0672 [95% CI +0.0566, +0.0781]
A better on 205 examples, B better on 5
difference is significant at 95%
```

## ragtruth / flag_precision

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid eval/results/2026-12-15_ragtruth_test_nli-xsmall --metric flag_precision
flag_precision: A = 0.162, B = 0.144
A - B = +0.0180 [95% CI +0.0122, +0.0237]
A better on 205 examples, B better on 5
difference is significant at 95%
```

## ragtruth / flag_recall

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid eval/results/2026-12-15_ragtruth_test_nli-xsmall --metric flag_recall
flag_recall: A = 0.763, B = 0.798
A - B = -0.0350 [95% CI -0.0595, -0.0123]
A better on 205 examples, B better on 5
difference is significant at 95%
```

## ragtruth / flag_f1

```
$ uv run python eval/compare_runs.py eval/results/2026-12-16_ragtruth_test_nli-xsmall-hybrid eval/results/2026-12-15_ragtruth_test_nli-xsmall --metric flag_f1
flag_f1: A = 0.267, B = 0.244
A - B = +0.0232 [95% CI +0.0145, +0.0321]
A better on 205 examples, B better on 5
difference is significant at 95%
```
