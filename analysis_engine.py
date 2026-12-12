"""Chronological replay for source-specific heartbeat latency thresholds."""

from collections import defaultdict
from math import ceil
from random import Random



def demo():
    rng = Random(509)
    rows = []
    for source, jitter in enumerate([8, 12, 30, 60, 90, 120, 150, 180]):
        for i in range(800):
            outage = i >= 400 and rng.random() < .07
            extra = rng.uniform(0, jitter)*(1.25 if i >= 600 else 1)
            if outage:
                extra += rng.uniform(60, 270)
            rows.append(dict(source=f"feed-{source+1}", sequence=i, cadence_sec=300,
                             interval_sec=round(300+extra, 2), outage=outage))
    return dict(intervals=rows, warmup=400, fixed_grace=120, quantile=.99)


def evaluate(data, now):
    from math import isfinite
    history = defaultdict(dict)
    warm, grace, q = data["warmup"], data["fixed_grace"], data["quantile"]
    if not (type(warm) is int and warm > 0 and 0 < q <= 1 and
            isfinite(grace) and grace >= 0 and data["intervals"]):
        raise ValueError("invalid replay parameters")
    for row in data["intervals"]:
        source, seq = row["source"], row["sequence"]
        if (type(seq) is not int or seq in history[source] or type(row["outage"]) is not bool
                or any(not isfinite(row[k]) or row[k] <= 0 for k in ("interval_sec", "cadence_sec"))):
            raise ValueError("invalid interval or duplicate sequence")
        history[source][seq] = row
    totals = {"fixed": [0, 0, 0], "calibrated": [0, 0, 0]}
    evidence = []
    for name, stream in sorted(history.items()):
        ordered = [stream[k] for k in sorted(stream)]
        if len(ordered) <= warm:
            raise ValueError("each source needs a calibration and test period")
        delays = sorted(max(0, r["interval_sec"]-r["cadence_sec"]) for r in ordered[:warm])
        calibrated = delays[ceil(q*warm)-1]
        for method, limit in (("fixed", grace), ("calibrated", calibrated)):
            tp = fp = fn = 0
            waits = []
            for r in ordered[warm:]:
                fired = r["interval_sec"] > r["cadence_sec"]+limit
                if r["outage"] and fired:
                    tp += 1
                    waits.append(r["cadence_sec"]+limit)
                elif fired:
                    fp += 1
                elif r["outage"]:
                    fn += 1
            totals[method] = [a+b for a, b in zip(totals[method], (tp, fp, fn))]
            evidence.append(dict(source=name, policy=method, grace_sec=limit, tp=tp, fp=fp, fn=fn,
                                 mean_seconds_since_receipt=sum(waits)/tp if tp else None))
    scores = {}
    for method, (tp, fp, fn) in totals.items():
        scores[method] = dict(tp=tp, fp=fp, fn=fn, precision=tp/(tp+fp) if tp+fp else None,
                              recall=tp/(tp+fn) if tp+fn else None,
                              f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None)
    def f1(key):
        value = scores[key]["f1"]
        return round(value, 3) if value is not None else None
    return dict(metrics={"Fixed F1": f1("fixed"), "Calibrated F1": f1("calibrated"),
                         "Fixed false alerts": scores["fixed"]["fp"],
                         "Tuned false alerts": scores["calibrated"]["fp"]},
                scores=scores, evidence=evidence)
