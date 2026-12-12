"""Build a self-contained scenario explorer from a validated snapshot."""

from collections import defaultdict
import argparse
import csv
import io
import json
from datetime import timedelta
from html import escape
from pathlib import Path
from random import Random

from log_continuity import FIELDS, analyze, instant, load

ROOT = Path(__file__).resolve().parent
NOW = instant("2026-12-01T12:00Z")
COLOR = "#205ac8"
LIGHT = "#7ecbff"
RED = "#df605f"
GOLD = "#e69a39"
GRID = "#e5ebf3"


def label(x, y, text, anchor="start"):
    value = "".join(c for c in str(text) if c.isprintable())
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}">{escape(value)}</text>'


def rect(x, y, w, h, color, title=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{color}">'
            f'<title>{escape(str(title))}</title></rect>')


def finish(setting, score, metrics, rows, chart):
    rows.sort(key=lambda r: (r[0], r[1][0]))
    svg = ('<svg viewBox="0 0 720 224" role="img" aria-label="' +
           META["chartTitle"] + '">' + "".join(chart) + '</svg>')
    return dict(label=setting, score=score, metrics=metrics, rows=rows, svg=svg)


def build(rows, now, demo=False):
    analyze(rows, now)  # Enforce the same input contract as the CLI.
    runs = scenarios(rows, now)
    source = "Synthetic" if demo else "Local CSV"
    return dict(**META, color=COLOR, light=LIGHT, runs=runs,
                origin=f"{source}   /   {now:%d %b %Y · %H:%M UTC}")


def render(model):
    payload = json.dumps(model, separators=(",", ":")).replace("<", "\\u003c")
    return (ROOT / "template.html").read_text(encoding="utf-8").replace("__MODEL__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", type=Path)
    parser.add_argument("--as-of", type=instant)
    parser.add_argument("--format", choices=("html", "json", "csv"), default="html")
    args = parser.parse_args()
    if bool(args.csv) != bool(args.as_of):
        parser.error("supply a CSV and --as-of together or omit both")
    if args.csv and args.format == "csv":
        parser.error("CSV generation is for the demo only")
    try:
        rows = load(args.csv) if args.csv else sample()
        if args.format == "csv":
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
            print(buf.getvalue(), end="")
            return
        model = build(rows, args.as_of or NOW, not args.csv)
        if args.format == "json":
            print(json.dumps({**model, "runs": [
                {k: v for k, v in r.items() if k != "svg"} for r in model["runs"]
            ]}, indent=2))
        else:
            print(render(model))
    except (OSError, ValueError, OverflowError, csv.Error) as exc:
        parser.error(str(exc))


META = {
    "title": "Telemetry continuity",
    "subtitle": "Reconstruct blind intervals and measure the effect of ingestion tolerance.",
    "chartTitle": "Silence by source · 24 hours",
    "caption": "UTC hours · blue within tolerance · amber under 15 min silent · red 15+ min",
    "control": "Late arrival grace",
    "explain": "Each receipt restarts the cadence clock. Extra tolerance reduces reported silence but delays the first warning.",
    "comparison": "Compared with 2 minutes of grace. Concurrent sources contribute separately.",
    "unit": "silent min",
    "notes": "Top eight sources by silence. Gray means no observation. Shared hours suggest a common issue but do not prove simultaneous outages.",
    "base": 2,
    "headers": [
        "Source",
        "Intervals",
        "Silent min",
        "Coverage %"
    ],
    "states": [
        "Silent",
        "Recovered",
        "On time"
    ],
    "brand": "Log Continuity"
}


def sample():
    rng = Random(33)
    data = []
    for i, name in enumerate(["Identity", "Cloud audit", "Endpoint", "VPN", "Email", "DNS", "Storage", "Firewall"]):
        for slot in range(289):
            if slot and (rng.random() < .03 or
                         (155 <= slot < 169 and i < 5) or
                         (i % 3 == 0 and slot >= 279-i) or
                         (31+i*14 <= slot < 36+i*14)):
                continue
            time = NOW-timedelta(minutes=5*(288-slot))
            data.append(dict(source=name, cadence_minutes="5", heartbeat=time.isoformat()))
    return data


def scenarios(rows, now):
    streams, cadence = defaultdict(set), {}
    for r in rows:
        streams[r["source"]].add(instant(r["heartbeat"]))
        cadence[r["source"]] = int(r["cadence_minutes"])*60
    runs = []
    for grace in (0, 1, 2, 5, 10):
        records, cells = [], {}
        start = now-timedelta(hours=24)
        for name, times in streams.items():
            ordered = sorted(times)
            bins = [0.0]*24
            budget = cadence[name]+60*grace
            gaps = []
            for a, b in zip(ordered, ordered[1:]+[now]):
                if (b-a).total_seconds() <= budget or b <= start:
                    continue
                left = max(start, a+timedelta(seconds=budget))
                for j in range(24):
                    hour = start+timedelta(hours=j)
                    bins[j] += max(0, (min(b, hour+timedelta(hours=1))-max(left, hour)).total_seconds())
                gaps.append([left.isoformat(), b.isoformat()])
            cells[name] = bins
            live = (now-ordered[-1]).total_seconds() > budget
            exposure = (now-max(start, ordered[0])).total_seconds()
            coverage = round(100*(1-sum(bins)/exposure), 2) if exposure else None
            records.append((0 if live else 1 if gaps else 2,
                            [name, len(gaps), round(sum(bins)/60, 2), coverage if coverage is not None else "N/A"],
                            dict(gaps_utc=gaps, cadence_seconds=cadence[name],
                                 last_seen=ordered[-1].isoformat(), observed_seconds=exposure)))
        chart = []
        for j in range(0,24,3):
            chart.append(label(132+j*24, 17, (start+timedelta(hours=j)).strftime("%H:%M")))
        for i, k in enumerate(sorted(cells, key=lambda k: (-sum(cells[k]), k))[:8]):
            y = 28+24*i
            chart.append(label(2, y+15, k[:15]))
            first = min(streams[k])
            for j, seconds in enumerate(cells[k]):
                color = RED if seconds >= 900 else GOLD if seconds else "#d7eafe"
                if start+timedelta(hours=j+1) <= first:
                    color = GRID
                chart.append(rect(132+j*24, y, 21, 20, color, f"{seconds/60:.2f} min silent"))
        total = round(sum(map(sum, cells.values()))/60, 2)
        shared = sum(sum(hours[j]>0 for hours in cells.values()) >= 3 for j in range(24))
        runs.append(finish(f"{grace}m", total, [
            ("Log sources", len(cells), "Trailing 24 hours"),
            ("Silent minutes", total, "Sum across sources"),
            ("Still silent", sum(r[0]==0 for r in records), "Past grace at cutoff"),
            ("Shared hours", shared, "3+ sources with gaps")], records, chart))
    return runs


if __name__ == "__main__":
    main()
