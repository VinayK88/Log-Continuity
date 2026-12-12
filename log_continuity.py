"""Reconstruct missing heartbeat intervals for each security log source."""

import argparse
import visuals
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("include a UTC offset on every timestamp")
    return dt.astimezone(timezone.utc)


def number(value):
    n = int(value)
    if n <= 0:
        raise ValueError("expected a positive integer")
    return n


def load(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError(f"expected columns {FIELDS}")
        rows = []
        for row in reader:
            if None in row or any(v is None or not v.strip() for v in row.values()):
                raise ValueError(f"incomplete or extra fields near line {reader.line_num}")
            rows.append({k: v.strip() for k, v in row.items()})
        if not rows:
            raise ValueError("empty export")
        return rows


FIELDS = "source,cadence_minutes,heartbeat".split(",")


def analyze(rows, now):
    streams = {}
    duplicates = 0
    for r in rows:
        cadence = number(r["cadence_minutes"])
        previous, times = streams.setdefault(r["source"], (cadence, set()))
        time = instant(r["heartbeat"])
        if time > now or cadence != previous:
            raise ValueError("future heartbeat or inconsistent cadence")
        duplicates += int(time in times)
        times.add(time)

    findings = []
    for source, (minutes, times) in sorted(streams.items()):
        ordered = sorted(times)
        for i, start in enumerate(ordered):
            ongoing = i == len(ordered) - 1
            end = now if ongoing else ordered[i + 1]
            # A received heartbeat at the deadline fills that slot.
            elapsed = end - start
            micros = elapsed // timedelta(microseconds=1)
            missed = (micros - int(not ongoing)) // (minutes * 60_000_000)
            if missed:
                findings.append(dict(source=source, after=start.isoformat(),
                                     until=end.isoformat(), ongoing=ongoing,
                                     missed_slots=missed))
    return dict(sources=len(streams), duplicates=duplicates, findings=findings)


def enrich(rows, now, result):
    """Attach triage evidence and return metrics, bar values and chart scale."""
    findings = result["findings"]
    coverage = {}
    for r in rows:
        coverage.setdefault(r["source"], set()).add(instant(r["heartbeat"]))
    summary = {key: dict(received=len(times), missed=0,
                         last_seen=max(times).isoformat(), outstanding=0)
               for key, times in sorted(coverage.items())}
    for item in findings:
        stats = summary[item["source"]]
        stats["missed"] += item["missed_slots"]
        if item["ongoing"]:
            stats["outstanding"] = item["missed_slots"]
        item["decision"] = "Check collector" if item["ongoing"] else "Verify backfill"
    for stats in summary.values():
        total = stats["received"] + stats["missed"]
        stats["receipt_pct"] = round(100 * stats["received"] / total, 2)
    result["coverage"] = summary
    missed = sum(s["missed"] for s in summary.values())
    return ([("Sources", len(summary)), ("Missed slots", missed),
             ("Open gaps", sum(x["ongoing"] for x in findings))],
            [(k, v["missed"]) for k, v in summary.items()], missed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?")
    parser.add_argument("--as-of", type=instant, help="ISO 8601 timestamp with offset")
    parser.add_argument("--fail-on-findings", action="store_true")
    parser.add_argument("--format", choices=["json", "svg", "html"], default="json")
    args = parser.parse_args()
    if args.csv and not args.as_of:
        parser.error("specify --as-of for your own export")
    try:
        rows = load(args.csv or Path(__file__).with_name("sample.csv"))
        cutoff = args.as_of or instant("2026-12-01T12:00:00Z")
        result = analyze(rows, cutoff)
        result["as_of"] = cutoff.isoformat()
        view = enrich(rows, cutoff, result)
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        parser.error(str(exc))
    if args.format == "json":
        print(json.dumps(result, indent=2))
    else:
        graphic = visuals.svg(view, cutoff, not args.csv)
        print(graphic if args.format == "svg" else visuals.html(result, graphic))
    return int(args.fail_on_findings and bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
