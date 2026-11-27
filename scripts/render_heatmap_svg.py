"""Render data/contributions.json as an animated contribution heatmap.

    python scripts/render_heatmap_svg.py     # -> contrib-heatmap.svg

53-week x 7-day grid of rounded boxes. Each box fades in with a delay based on
col + row, so the grid reveals itself diagonally over about a second and then
freezes. No looping: a permanently animating image on a profile page is noise.
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "contributions.json"
OUT = ROOT / "contrib-heatmap.svg"

BOX = 11
GAP = 3
PITCH = BOX + GAP
LEFT = 30
TOP = 26
FOOTER = 46

PALETTE = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353", "#69f0a0"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FONT_STACK = "'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def load_days() -> dict:
    if not SOURCE.exists():
        raise SystemExit(
            "[heatmap] data/contributions.json not found.\n"
            "          run: python scripts/fetch_contributions.py"
        )
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def grid_origin(first: date) -> date:
    """Back up to the Sunday that starts the first column."""
    return first - timedelta(days=first.isoweekday() % 7)


def level_of(day: dict, bright_threshold: int) -> int:
    level = min(int(day.get("level") or 0), 4)
    if level >= 4 and day.get("count", 0) >= bright_threshold:
        return 5  # neon top end so genuinely busy days stand out
    return level


def build(data: dict, cfg: dict) -> str:
    palette = cfg["colors"].get("palette") or PALETTE
    colors = cfg["colors"]

    days = data["days"]
    origin = grid_origin(date.fromisoformat(days[0]["date"]))
    cols = (date.fromisoformat(days[-1]["date"]) - origin).days // 7 + 1

    counts = sorted(d["count"] for d in days if d["count"] > 0)
    bright = counts[int(len(counts) * 0.95)] if counts else 10**9

    width = LEFT + cols * PITCH + 14
    height = TOP + 7 * PITCH + FOOTER

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{data["total"]} contributions in the last year">',
        f"<title>{data['total']} contributions in the last year</title>",
    ]

    # Month labels: only when there is room, so they never collide.
    last_label = -10
    seen_months = set()
    for day in days:
        d = date.fromisoformat(day["date"])
        col = (d - origin).days // 7
        key = (d.year, d.month)
        if d.day <= 7 and key not in seen_months and col - last_label >= 3:
            seen_months.add(key)
            last_label = col
            out.append(
                f'<text x="{LEFT + col * PITCH}" y="{TOP - 10}" font-family="{FONT_STACK}" '
                f'font-size="10" fill="{colors["text"]}">{MONTHS[d.month - 1]}</text>'
            )

    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(
            f'<text x="{LEFT - 8}" y="{TOP + row * PITCH + BOX - 1}" text-anchor="end" '
            f'font-family="{FONT_STACK}" font-size="9" fill="{colors["text"]}">{label}</text>'
        )

    boxes: list[str] = []
    for day in days:
        d = date.fromisoformat(day["date"])
        offset = (d - origin).days
        col, row = divmod(offset, 7)
        x = LEFT + col * PITCH
        y = TOP + row * PITCH
        level = level_of(day, bright)
        begin = (col + row) * 0.015
        boxes.append(
            f'<rect x="{x}" y="{y}" width="{BOX}" height="{BOX}" rx="2.5" '
            f'fill="{palette[level]}" opacity="0">'
            f'<animate attributeName="opacity" values="0;1" begin="{begin:.3f}s" '
            f'dur="0.32s" fill="freeze"/></rect>'
        )
    out.extend(boxes)
    out.append(snake_layer(days, origin, cols, cfg))

    # Legend: Less -> More, right-aligned above the footer.
    legend_y = TOP + 7 * PITCH + 8
    swatches = len(palette)
    legend_x = width - 14 - swatches * (BOX + 3) - 54
    out.append(
        f'<text x="{legend_x - 6}" y="{legend_y + BOX - 1}" text-anchor="end" '
        f'font-family="{FONT_STACK}" font-size="9" fill="{colors["text"]}">Less</text>'
    )
    for i in range(swatches):
        out.append(
            f'<rect x="{legend_x + i * (BOX + 3)}" y="{legend_y}" width="{BOX}" '
            f'height="{BOX}" rx="2.5" fill="{palette[i]}"/>'
        )
    out.append(
        f'<text x="{legend_x + swatches * (BOX + 3) + 2}" y="{legend_y + BOX - 1}" '
        f'font-family="{FONT_STACK}" font-size="9" fill="{colors["text"]}">More</text>'
    )

    stats = data.get("stats", {})
    footer = (
        f'{data["total"]:,} contributions in the last year'
        f'  \u00b7  current streak {stats.get("currentStreak", 0)}d'
        f'  \u00b7  longest {stats.get("longestStreak", 0)}d'
    )
    out.append(
        f'<text x="{LEFT - 14}" y="{legend_y + BOX - 1}" font-family="{FONT_STACK}" '
        f'font-size="10" fill="{colors["text"]}">{footer}</text>'
    )

    out.append("</svg>")
    return "".join(out)


def snake_path(days: list[dict], origin: date, cols: int) -> list[tuple[int, int]]:
    """Serpentine route over the cells that actually exist, column by column."""
    existing: dict[int, set[int]] = {}
    for day in days:
        offset = (date.fromisoformat(day["date"]) - origin).days
        existing.setdefault(offset // 7, set()).add(offset % 7)

    path: list[tuple[int, int]] = []
    for col in range(cols):
        rows = sorted(existing.get(col, ()), reverse=(col % 2 == 1))
        path.extend((col, row) for row in rows)
    return path


def snake_layer(days: list[dict], origin: date, cols: int, cfg: dict) -> str:
    """A snake that glides over the grid once, then disappears.

    Each body segment carries the same x/y values list, offset by a negative
    begin so it trails the head. That is cheaper than a per-segment path, and
    the grid underneath keeps its real contribution colours.
    """
    options = cfg.get("snake") or {}
    if not options.get("enabled", True):
        return ""

    body_color = options.get("color") or cfg["colors"]["key"]
    segments = max(2, int(options.get("segments", 8)))
    step = max(10, int(options.get("step_ms", 32))) / 1000.0
    loops = int(options.get("loops", 1))
    repeat = str(loops) if loops > 0 else "indefinite"

    path = snake_path(days, origin, cols)
    if len(path) < 2:
        return ""

    points = [(LEFT + col * PITCH, TOP + row * PITCH) for col, row in path]
    xs = ";".join(str(x) for x, _ in points)
    ys = ";".join(str(y) for _, y in points)
    total = len(points) * step

    parts = [
        f'<animate attributeName="opacity" values="0;1;1;0" '
        f'keyTimes="0;0.03;0.90;1" dur="{total:.3f}s" repeatCount="{repeat}" '
        f'fill="freeze"/>'
    ]
    # Tail first, head last so the head paints on top.
    for index in range(segments - 1, -1, -1):
        begin = -index * step
        if index == 0:
            fill, rx, alpha = "#a5d6ff", 4.0, 1.0
        else:
            fill = body_color
            rx, alpha = 2.5, round(0.30 + 0.45 * (1 - index / segments), 2)
        parts.append(
            f'<rect x="{points[0][0]}" y="{points[0][1]}" width="{BOX}" height="{BOX}" '
            f'rx="{rx}" fill="{fill}" opacity="{alpha}">'
            f'<animate attributeName="x" values="{xs}" begin="{begin:.3f}s" '
            f'dur="{total:.3f}s" repeatCount="{repeat}" fill="freeze"/>'
            f'<animate attributeName="y" values="{ys}" begin="{begin:.3f}s" '
            f'dur="{total:.3f}s" repeatCount="{repeat}" fill="freeze"/></rect>'
        )

    return f'<g opacity="0">{"".join(parts)}</g>'


def main() -> int:
    cfg = config.load()
    data = load_days()
    OUT.write_text(build(data, cfg), encoding="utf-8")
    print(f"[heatmap] wrote {OUT.relative_to(ROOT)}  ({len(data['days'])} days)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
