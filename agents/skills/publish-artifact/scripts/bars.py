#!/usr/bin/env python3
"""Grouped bar chart as a standalone SVG, from a JSON spec. No dependencies.

Usage: bars.py spec.json out.svg

Spec:
{
  "title": "Time to first token for moved turns, by prompt size",
  "series": ["Recompute", "KVCR fetch", "Mooncake store"],   # legend order = color order
  "categories": ["< 8k", "8k-16k", "16k-32k", "> 32k"],
  "panels": [                                                 # 1-3 panels side by side
    {"title": "Median", "unit": "s", "values": [[0.47, 1.14, 3.80, 8.42], [...], [...]]}
  ],
  "decimals": 1,                                              # value labels, optional
  "note": "One 15-minute run per setup. 8x H100."             # bottom-right, optional
}
values[s][c] is series s in category c. Use null for a missing bar.
"""
import json
import math
import sys
from html import escape

# Validated categorical order (dataviz reference palette, light mode). Same entity, same slot, every chart.
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"]
SURFACE, GRID, AXIS, INK, MUTED = "#fcfcfb", "#e4e3df", "#b9b8b2", "#0b0b0b", "#52514e"
FONT = "-apple-system, Segoe UI, Helvetica, Arial, sans-serif"
BAR, GAP, PANEL_GAP = 22, 2, 60


def nice_ticks(vmax):
    raw = vmax / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    top = step * math.ceil(vmax / step)
    return [round(i * step, 10) for i in range(int(round(top / step)) + 1)], top


def fmt(v, decimals):
    return f"{v:,.{decimals}f}"


def column(x, y, w, h, color):
    r = min(4, h)
    return (
        f'<path d="M{x:.1f},{y + h:.1f} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} '
        f'H{x + w - r:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} V{y + h:.1f} Z" fill="{color}"/>'
    )


def render(spec):
    series, cats, panels = spec["series"], spec["categories"], spec["panels"]
    decimals = spec.get("decimals", 1)
    group = len(series) * BAR + (len(series) - 1) * GAP
    slot = max(group + 28, 72)
    panel_w = 50 + slot * len(cats)
    legend_w = sum(36 + 7 * len(name) for name in series)
    width = max(
        40 + len(panels) * panel_w + (len(panels) - 1) * PANEL_GAP + 20,
        60 + legend_w,
        60 + 6 * len(spec.get("note", "")),
        60 + 9 * len(spec["title"]),
    )
    top, bottom, height = 96, 340, 432
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="{FONT}">',
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        f'<text x="40" y="30" font-size="17" font-weight="600" fill="{INK}">{escape(spec["title"])}</text>',
    ]
    for p, panel in enumerate(panels):
        x0 = 40 + p * (panel_w + PANEL_GAP)
        vals = [v for row in panel["values"] for v in row if v is not None]
        ticks, ymax = nice_ticks(max(vals))
        scale = (bottom - top) / ymax
        unit = panel.get("unit", "")
        if panel.get("title") or unit:
            label = f'{panel["title"]} ({unit})' if panel.get("title") and unit else panel.get("title") or unit
            out.append(f'<text x="{x0}" y="{top - 30}" font-size="14" font-weight="600" fill="{INK}">{escape(label)}</text>')
        for t in ticks:
            y = bottom - t * scale
            out.append(f'<line x1="{x0 + 44}" x2="{x0 + panel_w}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
            tick = f"{t:,.0f}" if float(t).is_integer() else f"{t:g}"
            out.append(f'<text x="{x0 + 38}" y="{y + 4:.1f}" font-size="11" fill="{MUTED}" text-anchor="end">{tick}</text>')
        for c, cat in enumerate(cats):
            gx = x0 + 50 + c * slot + (slot - group) / 2
            for s in range(len(series)):
                v = panel["values"][s][c]
                if v is None:
                    continue
                h = v * scale
                x = gx + s * (BAR + GAP)
                out.append(column(x, bottom - h, BAR, h, COLORS[s]))
                out.append(
                    f'<text x="{x + BAR / 2:.1f}" y="{bottom - h - 5:.1f}" font-size="10" fill="{INK}" text-anchor="middle">{fmt(v, decimals)}</text>'
                )
            out.append(f'<text x="{gx + group / 2:.1f}" y="{bottom + 18}" font-size="12" fill="{MUTED}" text-anchor="middle">{escape(cat)}</text>')
        out.append(f'<line x1="{x0 + 44}" x2="{x0 + panel_w}" y1="{bottom}" y2="{bottom}" stroke="{AXIS}" stroke-width="1"/>')
    lx = 40
    for s, name in enumerate(series):
        out.append(f'<rect x="{lx}" y="{height - 58}" width="12" height="12" rx="3" fill="{COLORS[s]}"/>')
        out.append(f'<text x="{lx + 18}" y="{height - 48}" font-size="12" fill="{INK}">{escape(name)}</text>')
        lx += 36 + 7 * len(name)
    if spec.get("note"):
        out.append(f'<text x="40" y="{height - 20}" font-size="11" fill="{MUTED}">{escape(spec["note"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    spec_path, out_path = sys.argv[1], sys.argv[2]
    with open(spec_path) as f:
        svg = render(json.load(f))
    with open(out_path, "w") as f:
        f.write(svg)
