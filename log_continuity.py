"""Reconstruct missing heartbeat intervals for each security log source."""

import argparse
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, nargs="?")
    parser.add_argument("--as-of", type=instant, help="ISO 8601 timestamp with offset")
    parser.add_argument("--fail-on-findings", action="store_true")
    args = parser.parse_args()
    if args.csv and not args.as_of:
        parser.error("specify --as-of for your own export")
    try:
        rows = load(args.csv or Path(__file__).with_name("sample.csv"))
        result = analyze(rows, args.as_of or instant("2026-12-01T12:00:00Z"))
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(args.fail_on_findings and bool(result["findings"]))


if __name__ == "__main__":
    raise SystemExit(main())
