"""Offline visual reports. All data labels are treated as plain text."""

from html import escape
import json
from xml.sax.saxutils import escape as xml_escape


DOMAIN = "Telemetry reliability"
TITLE = "Heartbeat coverage"
CHART = "Missed slots by source"
KEY = "source"
ACCENT = "#63caff"


def clean(value):
    return "".join(c if c.isprintable() else " " for c in str(value))


def short(value, limit=24):
    s = clean(value)
    return s if len(s) <= limit else s[:limit-1] + "…"


def svg(view, cutoff, demo=False):
    metrics, series, scale = view
    ranked = sorted(series, key=lambda pair: (-pair[1], pair[0]))
    shown = ranked[:8]
    scale = max([scale, 1] + [value for _, value in ranked])
    height = 318 + 47 * max(1, len(shown))
    color = ACCENT
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 {height}" '
        f'width="960" height="{height}" role="img" aria-labelledby="title">',
        f'<title id="title">{TITLE} at {cutoff.isoformat()}</title>',
        f'<rect width="960" height="{height}" rx="20" fill="#0b1526"/>',
        '<g font-family="DejaVu Sans, sans-serif">',
    ]

    def label(x, y, value, size=16, fill="#edf5ff", weight=400, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
                     f'font-weight="{weight}" text-anchor="{anchor}">'
                     f'{xml_escape(clean(value))}</text>')

    muted = "#b2c4d9"
    label(36, 40, DOMAIN.upper(), 14, color, 700)
    label(924, 40, cutoff.strftime("%Y-%m-%d   %H:%M UTC"), 14, muted, 400, "end")
    label(34, 87, TITLE, 35, weight=700)
    for index, (name, value) in enumerate(metrics):
        x = 36 + index * 300
        parts.append(f'<rect x="{x}" y="110" width="288" height="91" rx="10" fill="#16263c"/>')
        label(x+17, 139, name, 16, muted)
        label(x+16, 181, value, 32, color, 700)
    label(36, 245, CHART, 19, weight=700)
    if not shown:
        label(36, 289, "No items in this queue", 16, muted)
    for i, (name, value) in enumerate(shown):
        y = 283 + 47*i
        label(36, y+6, short(name, 18), 16)
        parts.append(f'<rect x="256" y="{y-7}" width="538" height="14" rx="7" fill="#243850"/>')
        if value:
            width = 538 * value / scale
            parts.append(f'<rect x="256" y="{y-7}" width="{width:.3f}" height="14" rx="7" fill="{color}"/>')
        label(924, y+6, f"{value:g}", 17, weight=700, anchor="end")
    label(36, height-23, "SYNTHETIC SAMPLE" if demo else "EXPORT SNAPSHOT", 13, muted)
    label(924, height-23, f"{len(shown)} of {len(series)} groups", 13, muted, 400, "end")
    return "\n".join(parts + ["</g></svg>"])


def html(result, graphic):
    cards = []
    for item in result["findings"]:
        name = escape(item[KEY])
        action = escape(item["decision"])
        detail = escape(json.dumps(item, indent=2, ensure_ascii=False))
        cards.append(f"<details><summary>{name} · {action}</summary><pre>{detail}</pre></details>")
    extra = escape(json.dumps({k: v for k, v in result.items() if k != "findings"},
                              indent=2, ensure_ascii=False))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{TITLE}</title>
<style>
body{{max-width:960px;margin:3% auto;background:#08101c;color:#eef5ff;
font:16px/1.5 system-ui;padding:12px}} svg{{width:100%;height:auto}}
summary{{cursor:pointer;color:{ACCENT};font-weight:600}}
details,input{{border:1px solid #324766;background:#101d30;color:inherit;
border-radius:10px;padding:16px;margin:10px 0;overflow-wrap:anywhere}}
pre{{white-space:pre-wrap}}input{{font:inherit;width:95%;box-sizing:border-box}}
</style><main>{graphic}<h2>Review queue</h2>
<label>Filter by identifier, decision or evidence
<input type="search" id="filter"></label><output aria-live="polite"></output>
<section>{''.join(cards)}</section><details><summary>Full summary</summary>
<pre>{extra}</pre></details></main>
<script>
const field = document.querySelector('input');
function filterQueue() {{
  let count = 0;
  for (const row of document.querySelectorAll('section details')) {{
    row.hidden = !row.textContent.toLowerCase().includes(field.value.toLowerCase());
    if (!row.hidden) count++;
  }}
  document.querySelector('output').textContent = count + ' matching items';
}}
field.addEventListener('input', filterQueue);
filterQueue();
</script></html>"""
