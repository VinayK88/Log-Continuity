"""Rebuild the README figure from the same five scenarios as the dashboard."""

from html import escape

from studio import NOW, build, sample


def poster():
    data = build(sample(), NOW, True)
    runs = data["runs"]
    base = runs[data["base"]]
    color, light = data["color"], data["light"]
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 592" width="1200" height="592">',
           '<g font-family="DejaVu Sans, sans-serif" font-size="13" fill="#344866">']

    def box(x, y, w, h, fill, r=14):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')

    def text(x, y, s, size=15, fill="#1a2c48", weight=400, anchor="start"):
        out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')

    box(0, 0, 1200, 592, "#eef3f9", 22)
    box(0, 0, 1200, 116, "#0d1e38", 22)
    box(0, 94, 1200, 22, "#0d1e38", 0)
    text(32, 37, data["brand"].upper()+"    /    SCENARIO EXPLORER", 15, light, 700)
    text(30, 86, data["title"], 35, "white", 700)
    text(1168, 38, "SYNTHETIC DATA     /     01 DEC 2026", 14, "#b7c9de", 400, "end")
    text(1168, 84, data["control"]+"   ·   "+base["label"], 20, "white", 700, "end")
    for i, (name, value, note) in enumerate(base["metrics"]):
        x = 24+i*291
        box(x, 134, 279, 112, "white")
        text(x+18, 160, name.upper(), 14, "#52647e", 700)
        text(x+16, 202, value, 32, color, 700)
        text(x+18, 229, note, 14, "#52647e")
    box(24, 264, 770, 305, "white")
    text(47, 299, data["chartTitle"], 20, weight=700)
    text(47, 324, data["caption"], 14, "#52647e")
    out.append('<g transform="translate(47 332)">'+base["svg"].split(">", 1)[1][:-6]+'</g>')
    box(810, 264, 372, 305, "#112442")
    text(835, 300, "POLICY SENSITIVITY", 14, light, 700)
    text(835, 331, data["unit"].capitalize()+" by setting", 19, "white", 700)
    peak = max(run["score"] for run in runs)
    for i, run in enumerate(runs):
        y = 363+i*35
        text(835, y+5, run["label"], 15, "white")
        box(900, y-6, 188, 12, "#304866", 6)
        box(900, y-6, 188*run["score"]/peak, 12, light if run is base else "#8ca6c5", 6)
        text(1155, y+5, f'{run["score"]:g}', 15, "white", 700, "end")
    text(835, 546, "Highlighted bar = baseline", 14, "#bdd0e9")
    return "\n".join(out+["</g></svg>"])


if __name__ == "__main__":
    print(poster())
