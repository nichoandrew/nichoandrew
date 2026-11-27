"""Render the neofetch-style info card: info-card.svg.

    python scripts/make_info_card.py

    STATIC=1 python scripts/make_info_card.py   # frozen frame, no animation
                                                # (handy for local previews)

Content comes from scripts/config.json. Edit that file, not this one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "info-card.svg"

W = 490
PAD = 24
TITLE_H = 40
ROW_H = 50
FOOTER_H = 34
VALUE_X = 104
MAX_CHARS = 46
FONT_STACK = "'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def wrap(value: str, limit: int = MAX_CHARS, max_lines: int = 4) -> list[str]:
    words, lines, current = value.split(), [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if len(trial) <= limit:
            current = trial
            continue
        if current:
            lines.append(current)
        current = word
        if len(lines) == max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    if not lines:
        return [""]
    # If anything was left out, end on an ellipsis instead of a dangling separator.
    if " ".join(lines).rstrip("\u2026").strip() != value.strip():
        tail = lines[-1].rstrip(" \u00b7,;/-\u2013\u2014")
        lines[-1] = (tail[: limit - 1] + "\u2026") if len(tail) >= limit - 1 else tail + "\u2026"
    return lines


def build(cfg: dict, animate: bool) -> str:
    c = cfg["colors"]
    # Rows with an empty value are dropped, so removing "contact" from
    # config.json simply removes the Mail line instead of rendering ": ".
    rows = [
        (key, (cfg.get(field) or "").strip())
        for key, field in (
            ("Now", "now"),
            ("Prev", "prev"),
            ("Stack", "stack"),
            ("Wins", "highlights"),
            ("Mail", "contact"),
        )
    ]
    rows = [(key, value) for key, value in rows if value]

    # Pre-compute wrapped lines so the viewBox height matches the content.
    built = []
    for key, value in rows:
        lines = wrap(value)
        built.append((key, lines))

    height = TITLE_H + 46 + sum(ROW_H + (len(lines) - 1) * 17 for _, lines in built) + FOOTER_H

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" role="img" aria-label="Info card">'
        f"<title>{escape(cfg['name'])} - neofetch card</title>"
    )

    # Window chrome: traffic lights plus a fake shell prompt.
    parts.append(f'<rect x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="10" '
                 f'fill="none" stroke="{c["dim"]}" stroke-opacity="0.55"/>')
    for i, dot in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        parts.append(f'<circle cx="{PAD + i * 15}" cy="{TITLE_H / 2}" r="4.5" fill="{dot}"/>')
    parts.append(
        f'<text x="{PAD + 58}" y="{TITLE_H / 2 + 4}" font-family="{FONT_STACK}" '
        f'font-size="11" fill="{c["text"]}">{escape(cfg["prompt"])} ~ $ neofetch</text>'
    )
    parts.append(
        f'<line x1="0" y1="{TITLE_H}" x2="{W}" y2="{TITLE_H}" '
        f'stroke="{c["dim"]}" stroke-opacity="0.55"/>'
    )

    # Header: name and role.
    y = TITLE_H + 26
    parts.append(
        f'<g opacity="0"><animate attributeName="opacity" values="0;1" begin="0.05s" '
        f'dur="0.35s" fill="freeze"/>'
        f'<text x="{PAD}" y="{y}" font-family="{FONT_STACK}" font-size="16" '
        f'font-weight="700" fill="#e6edf3">{escape(cfg["name"])}</text>'
        f'<text x="{PAD}" y="{y + 20}" font-family="{FONT_STACK}" font-size="11" '
        f'fill="{c["accent"]}">{escape(cfg["role"])}</text></g>'
    )
    parts.append(
        f'<line x1="{PAD}" y1="{y + 30}" x2="{W - PAD}" y2="{y + 30}" '
        f'stroke="{c["dim"]}" stroke-opacity="0.55"/>'
    )

    # Key/value rows, each fading and sliding in on a short stagger.
    y = y + 52
    for i, (key, lines) in enumerate(built):
        begin = 0.18 + i * 0.11
        tf = "" if not animate else (
            f'<animate attributeName="opacity" values="0;1" begin="{begin:.2f}s" '
            f'dur="0.30s" fill="freeze"/>'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="0 7;0 0" begin="{begin:.2f}s" dur="0.30s" fill="freeze"/>'
        )
        opacity = "1" if not animate else "0"
        parts.append(f'<g opacity="{opacity}">{tf}')
        parts.append(
            f'<text x="{VALUE_X - 14}" y="{y}" text-anchor="end" '
            f'font-family="{FONT_STACK}" font-size="11.5" font-weight="700" '
            f'fill="{c["key"]}">{escape(key)}</text>'
        )
        parts.append(
            f'<text x="{VALUE_X - 4}" y="{y}" text-anchor="end" '
            f'font-family="{FONT_STACK}" font-size="11.5" '
            f'fill="{c["dim"]}">:</text>'
        )
        for n, line in enumerate(lines):
            parts.append(
                f'<text x="{VALUE_X + 6}" y="{y + n * 17}" font-family="{FONT_STACK}" '
                f'font-size="11.5" fill="#c9d1d9">{escape(line)}</text>'
            )
        parts.append("</g>")
        y += ROW_H + (len(lines) - 1) * 17

    # Footer.
    y = height - 14
    parts.append(
        f'<text x="{PAD}" y="{y}" font-family="{FONT_STACK}" font-size="10" '
        f'fill="{c["dim"]}">{escape(cfg["timezone"])}  \u00b7  '
        f'{escape(cfg["username"])}</text>'
    )
    parts.append(
        f'<text x="{W - PAD}" y="{y}" text-anchor="end" font-family="{FONT_STACK}" '
        f'font-size="10" fill="{c["dim"]}">'
        f'{"generated daily" if animate else "static frame"}</text>'
    )

    parts.append("</svg>")
    return "".join(parts)


def main() -> int:
    cfg = config.load()
    animate = os.environ.get("STATIC") != "1"
    OUT.write_text(build(cfg, animate), encoding="utf-8")
    print(f"[card] wrote {OUT.relative_to(ROOT)}  ({'animated' if animate else 'static'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
