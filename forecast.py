"""Out-of-time outcome prediction for offline decision support."""

import argparse
import json
from datetime import date, timedelta
from math import exp, isfinite, log, sqrt
from random import Random
from statistics import mean, pstdev

FEATURES = ["prior_gaps_24h","delay_p95_sec","collector_load_pct","queue_depth"]
TARGET = "Will the next hour include a missed heartbeat?"
HORIZON_DAYS = 1


def sigmoid(x):
    return 1 / (1 + exp(-max(-35, min(35, x))))


def synthetic():
    """Independent simulated cohorts. The outcome is sampled, never thresholded."""
    rng = Random(398)
    scales, effects = [8,120,100,800], [1.35,1.65,0.65,0.85]
    rows = []
    for i in range(600):
        day = date(2024, 1, 1) + timedelta(days=i)
        sample = [rng.randint(int(f in ("priority_number", "staffed_responders", "deployments")), n)
                  for f, n in zip(FEATURES, scales)]
        z = -1.45 + sum(w*(2*x/n-1) for w, x, n in zip(effects, sample, scales))
        # Later cohorts have a higher underlying event rate.
        outcome = int(rng.random() < sigmoid(z + .45*(i >= 480)))
        rows.append(dict(id=f"unit-{i:04}", observed=day.isoformat(),
                         known=(day+timedelta(days=HORIZON_DAYS)).isoformat(),
                         x=dict(zip(FEATURES, sample)), y=outcome))
    return rows


def vector(features):
    if not isinstance(features, dict) or set(features) != set(FEATURES):
        raise ValueError("wrong feature set")
    values = [features[k] for k in FEATURES]
    for key, x in zip(FEATURES, values):
        if type(x) not in (float, int) or not isfinite(x) or not 0 <= x <= 1e9:
            raise ValueError("invalid numeric feature")
        if key in ("team_prevalence_pct", "collector_load_pct") and x > 100:
            raise ValueError("invalid percentage")
        if key == "priority_number" and x not in (1, 2, 3):
            raise ValueError("invalid priority")
    return values


def split(rows):
    if not 100 <= len(rows) <= 10000:
        raise ValueError("expected 100 to 10000 historical examples")
    seen = set()
    for r in rows:
        if not isinstance(r["id"], str) or not r["id"] or r["id"] in seen:
            raise ValueError("expected unique event identifiers")
        seen.add(r["id"])
        if type(r["y"]) is not int or r["y"] not in (0, 1):
            raise ValueError("expected binary outcomes")
        if date.fromisoformat(r["known"]) < date.fromisoformat(r["observed"]):
            raise ValueError("label predates observation")
        vector(r["x"])
    ordered = sorted(rows, key=lambda r: (date.fromisoformat(r["observed"]), r["id"]))
    cutoff = date.fromisoformat(ordered[len(rows)*4//5]["observed"])
    train = [r for r in ordered if date.fromisoformat(r["known"]) < cutoff]
    test = [r for r in ordered if date.fromisoformat(r["observed"]) >= cutoff]
    if len(train) < 50 or len({r["y"] for r in train}) != 2:
        raise ValueError("insufficient mature training outcomes")
    return train, test, cutoff


def fit(train):
    x = [vector(r["x"]) for r in train]
    y = [r["y"] for r in train]
    mu = [mean(col) for col in zip(*x)]
    sd = [pstdev(col) or 1 for col in zip(*x)]
    design = [[1.] + [(v-m)/s for v, m, s in zip(row, mu, sd)] for row in x]
    base = mean(y)
    weights = [log(base/(1-base))] + [0.]*len(FEATURES)
    for _ in range(100):
        grad = [0.]*len(weights)
        for row, label in zip(design, y):
            err = sigmoid(sum(a*b for a, b in zip(weights, row))) - label
            for j, value in enumerate(row):
                grad[j] += err*value
        for j, g in enumerate(grad):
            weights[j] -= .35*(g/len(y) + (.015*weights[j] if j else 0))
    return dict(mean=mu, scale=sd, weights=weights, prevalence=base)


def predict(model, features):
    weights = model["weights"]
    terms = {k: w*(v-m)/s for k, w, v, m, s in
             zip(FEATURES, weights[1:], vector(features), model["mean"], model["scale"])}
    return dict(probability=sigmoid(weights[0]+sum(terms.values())),
                log_odds_intercept=weights[0], log_odds_terms=terms)


def evaluate(rows):
    train, test, cutoff = split(rows)
    model = fit(train)
    scores = [predict(model, r["x"])["probability"] for r in test]
    labels = [r["y"] for r in test]
    base = model["prevalence"]
    budget = max(1, len(test)//5)
    ranked = sorted(range(len(test)), key=lambda i: -scores[i])
    hits = sum(labels[i] for i in ranked[:budget])
    bins = []
    for j in range(5):
        ix = [i for i, p in enumerate(scores) if min(4, int(5*p)) == j]
        if ix:
            bins.append(dict(count=len(ix), predicted=round(mean(scores[i] for i in ix), 4),
                             observed=round(mean(labels[i] for i in ix), 4)))
    return dict(target=TARGET, cutoff=cutoff.isoformat(), trained=len(train),
                excluded=len(rows)-len(train)-len(test), tested=len(test),
                base_brier=round(mean((base-y)**2 for y in labels), 4),
                model_brier=round(mean((p-y)**2 for p, y in zip(scores, labels)), 4),
                test_rate=round(mean(labels), 4), review_budget=budget, positives_found=hits,
                precision=round(hits/budget, 4), calibration=bins, model=model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", nargs="?")
    parser.add_argument("--example", action="store_true")
    parser.add_argument("--score", help="JSON object containing one feature vector")
    args = parser.parse_args()
    if args.history:
        with open(args.history, encoding="utf-8") as stream:
            records = json.load(stream)
    else:
        records = synthetic()
    result = records if args.example else evaluate(records)
    if args.score and not args.example:
        result["prediction"] = predict(result["model"], json.loads(args.score))
    print(json.dumps(result, indent=2, allow_nan=False))
