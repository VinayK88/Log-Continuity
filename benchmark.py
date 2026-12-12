"""Replay a synthetic benchmark or a supplied JSON scenario."""

import argparse
import json
from html import escape
from pathlib import Path

from analysis_engine import demo, evaluate
from studio import NOW, instant, analyze, COLOR, META


def run(data):
    now = instant(data["as_of"])
    if "rows" in data:
        if not data["rows"]:
            raise ValueError("empty snapshot")
        analyze(data["rows"], now)
    return dict(as_of=now.isoformat(), **evaluate(data, now))


def report(result, source):
    title = escape(META["brand"])
    cards = "".join(f'<div><small>{escape(k)}</small><b>{v if v is not None else "N/A"}</b></div>'
                    for k, v in result["metrics"].items())
    extra = {k: v for k, v in result.items() if k not in ("metrics", "evidence")}
    entries = result["evidence"]
    cols = list(dict.fromkeys(k for r in entries for k in r))
    def fmt(value):
        return escape(json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value)
    head = "".join(f"<th>{escape(k.replace('_', ' '))}</th>" for k in cols)
    rows = "".join("<tr>"+"".join(f"<td>{fmt(r.get(k))}</td>" for k in cols)+"</tr>" for r in entries)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Evaluation</title><style>
body{{margin:4%;color:#1b304a;background:#f3f6fa;font:15px/1.5 system-ui}}
section{{display:flex;flex-wrap:wrap;gap:12px}}div,article,details{{background:white;padding:18px;
border-radius:12px;overflow:auto}}div{{flex:1;min-width:135px;border-top:3px solid {COLOR}}}
b{{display:block;color:{COLOR};font-size:30px}}input{{padding:10px;margin:18px 0}}
table{{border-collapse:collapse;text-align:left}}th,td{{padding:10px;border-bottom:1px solid #ddd}}
th{{text-transform:capitalize;background:#eef4fa}}td{{min-width:100px;max-width:380px;overflow-wrap:anywhere}}
</style><h1>{title} · {source}</h1><section>{cards}</section>
<details><summary>Run details</summary><pre>{escape(json.dumps(extra, indent=2))}</pre></details>
<label>Filter evidence <input type="search"></label> <output>{len(entries)} records</output>
<article><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></article>
<script>document.querySelector("input").oninput=function(){{
let n=0;for(const row of document.querySelectorAll("tbody tr")){{
row.hidden=!row.textContent.toLowerCase().includes(this.value.toLowerCase());if(!row.hidden)n++;
}}document.querySelector("output").textContent=n+" records";}}</script></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="?", type=Path)
    parser.add_argument("--format", choices=["input", "json", "html"], default="json")
    args = parser.parse_args()
    try:
        data = (json.loads(args.scenario.read_text(encoding="utf-8")) if args.scenario else
                dict(as_of=NOW.isoformat(), **demo()))
        if args.format == "html":
            print(report(run(data), "Local scenario" if args.scenario else "Synthetic benchmark"))
        else:
            print(json.dumps(data if args.format == "input" else run(data), indent=2, allow_nan=False))
    except (KeyError, ValueError, TypeError, OSError, OverflowError) as exc:
        parser.error(str(exc))
