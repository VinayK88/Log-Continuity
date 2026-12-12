# Feed gap prediction

**Will the next hour include a missed heartbeat?** Use this experiment to evaluate a review queue. The service leaves all enforcement and operational decisions to the reviewer.

## Feature contract

| Input at decision time | Definition |
| --- | --- |
| `prior_gaps_24h` | Missed intervals over the previous day |
| `delay_p95_sec` | 95th percentile of ingestion delay during the previous day |
| `collector_load_pct` | Collector utilization at prediction time |
| `queue_depth` | Queued events at prediction time |

Each JSON record contains a unique event `id`, an observation date `observed`, the date the outcome became available `known`, the feature object `x` and a binary outcome `y` (1 for yes, 0 for no). Use ISO calendar dates. Only include values available when the forecast would have been made.

## Evaluation design

1. Sort by observation date. Reserve the last fifth for a future-period test, keeping dates together.
2. Exclude training labels unavailable before the cutoff. In the synthetic run 1 rows are excluded. No test outcomes affect scaling or fitting.
3. Standardize with training statistics. Fit L2-regularized logistic regression with 100 full-batch gradient steps, learning rate 0.35 and penalty 0.015 on slopes.
4. Compare probability error with the constant training prevalence. Rank the test set by probability and assess the top fifth. The candidate uses this same frozen training fit.

### Synthetic holdout · 2025-04-25 onward

| Training | Test | Event rate | Baseline Brier | Model Brier | Precision at 24 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 479 | 120 | 37.5% | 0.2543 | 0.1790 | 87.5% |

### Calibration by nonempty probability band

| Examples | Mean predicted | Observed |
| ---: | ---: | ---: |
| 64 | 10.5% | 14.1% |
| 32 | 27.3% | 46.9% |
| 16 | 48.2% | 81.3% |
| 8 | 67.3% | 100.0% |

Compare predicted and observed rates before interpreting a score as a probability. The simulator deliberately increases the event rate during the final period. The labels come from a stochastic logistic process with the same features the model sees. A good score is expected here. Real deployment needs independent labels, cohort checks, operational cost estimates and a new prospective evaluation.

Late arrival and true data loss are different outcomes. Retrain after changing collector cadence or capacity.

## Reproduce

```sh
python3 forecast.py --example > history.json
python3 forecast.py history.json --score '{"prior_gaps_24h":4,"delay_p95_sec":60,"collector_load_pct":50,"queue_depth":400}'
python3 -m unittest test_forecast
```

The prediction includes signed log-odds contributions. Add the intercept and terms, then apply the sigmoid to recover the estimate. Contributions describe the model, not causation. Each run fits from scratch. The CLI accepts 100–10,000 events and requires at least 50 mature training labels spanning both outcomes.

[Estimator](forecast.py) · [Full results](evaluation.json) · [Reproduction tests](test_forecast.py)
