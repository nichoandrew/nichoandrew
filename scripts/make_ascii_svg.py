"""Convert source-prepped.png into a self-typing monochrome ASCII SVG.

    python scripts/make_ascii_svg.py          # needs source-prepped.png
    python scripts/make_ascii_svg.py --demo   # synthetic placeholder, no photo

Writes portrait.svg at the repo root.

How the animation works: every row of text is clipped by a <rect> whose width
animates from 0 to full over ROW_DUR seconds, with the rows staggered top to
bottom. A small block "cursor" rides the wipe edge and fades out when the row
is done. It plays once and freezes -- no looping.

Motion is SMIL (<animate>) rather than CSS, because an SVG loaded through
<img> on GitHub runs SMIL reliably in every browser while keeping the file
self-contained.
"""

from __future__ import annotations

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "source-prepped.png"
OUT = ROOT / "portrait.svg"

CHAR_ASPECT = 0.50  # a monospace glyph is about half as wide as the line is tall
FONT_SIZE = 10.0
CHAR_W = FONT_SIZE * 0.60
LINE_H = FONT_SIZE * 1.14
ROW_DUR = 0.28
ROW_STAGGER = 0.045

FONT_STACK = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"


# The photo is cut out onto pure white and the page is dark, so the picture is
# drawn as *ink*: a dark hair pixel becomes a dense glyph. The catch is that
# bright skin also lands on the empty end of the ramp, which is why the
# forehead used to punch a hole straight through the head. So subject pixels
# are mapped into [FLOOR_INDEX, last] instead of [0, last]: lit skin still gets
# a glyph (thin, but present) while hair and shadows keep the dense end.
FLOOR_INDEX = 4  # ramp[4] == "-"; raise it to lighten the face, lower to darken
BG_CUTOFF = 250  # >= this is the pure-white cut-out background -> space
TONE_GAMMA = 0.72  # < 1 lifts midtones so the face is not one flat block


def image_to_rows(
    img: Image.Image, cols: int, ramp: str, polarity: str = "positive"
) -> list[str]:
    """Downsample to a character grid; brightness picks the glyph.

    polarity="positive": light pixels become dense glyphs, which is a normal
    photo on a dark page (bright skin glows, dark hair recedes).
    polarity="ink": dark pixels become dense glyphs -- an ink drawing, where
    hair glows and the face goes dark. It reads as a negative once the
    background is blank, so "positive" is the default.
    """
    w, h = img.size
    rows = max(1, round(cols * (h / w) * CHAR_ASPECT))
    small = img.convert("L").resize((cols, rows), Image.LANCZOS)
    px = small.load()
    last = len(ramp) - 1
    floor = min(FLOOR_INDEX, last)
    span = last - floor
    ink = polarity == "ink"
    out: list[str] = []
    for y in range(rows):
        chars: list[str] = []
        for x in range(cols):
            value = px[x, y]
            if value >= BG_CUTOFF:
                chars.append(" ")
                continue
            t = value / 255
            if ink:
                index = floor + round(((1 - t) ** TONE_GAMMA) * span)
            else:
                index = round((t ** TONE_GAMMA) * last)
            chars.append(ramp[min(max(index, 0), last)])
        out.append("".join(chars))
    return out


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def placeholder_image(name: str) -> Image.Image:
    """A framed card with initials -- reads as ASCII, needs no photo.

    Most of the canvas stays pure white so it maps to the space glyph; only the
    frame, the initials and the caption carry density. A gradient blob looks
    like noise once it is reduced to 100 columns.
    """
    w, h = 720, 758  # 0.95 aspect, same as prep_photo's TARGET_ASPECT
    img = Image.new("RGB", (w, h), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle((38, 38, w - 38, h - 38), radius=30, outline=(18, 18, 18), width=6)
    initials = "".join(part[0] for part in name.split() if part)[:2].upper() or "AB"
    draw.text((w / 2, h * 0.44), initials, fill=(8, 8, 8), font=_font(320), anchor="mm")
    draw.text((w / 2, h * 0.72), "add your photo", fill=(150, 150, 150),
              font=_font(46), anchor="mm")
    return img


def build_svg(rows: list[str], cols: int, colors: dict) -> str:
    width = cols * CHAR_W
    height = len(rows) * LINE_H
    total = len(rows) * ROW_STAGGER + ROW_DUR

    defs: list[str] = []
    body: list[str] = []

    for i, row in enumerate(rows):
        y = i * LINE_H
        begin = i * ROW_STAGGER
        clip_id = f"r{i}"
        defs.append(
            f'<clipPath id="{clip_id}"><rect x="0" y="{y:.2f}" width="0" '
            f'height="{LINE_H:.2f}">'
            f'<animate attributeName="width" values="0;{width:.2f}" '
            f'begin="{begin:.3f}s" dur="{ROW_DUR}s" fill="freeze"/>'
            f"</rect></clipPath>"
        )
        if row.strip():
            body.append(
                f'<g clip-path="url(#{clip_id})">'
                f'<text xml:space="preserve" x="0" y="{y + LINE_H * 0.80:.2f}" '
                f'textLength="{width:.2f}" lengthAdjust="spacing">'
                f"{escape(row)}</text></g>"
            )
        body.append(
            f'<rect x="0" y="{y:.2f}" width="{CHAR_W:.2f}" height="{LINE_H:.2f}" '
            f'fill="{colors["accent"]}" opacity="0">'
            f'<animate attributeName="x" values="0;{width:.2f}" '
            f'begin="{begin:.3f}s" dur="{ROW_DUR}s" fill="freeze"/>'
            f'<animate attributeName="opacity" values="0;1;1;0" '
            f'keyTimes="0;0.05;0.9;1" begin="{begin:.3f}s" dur="{ROW_DUR}s" '
            f'fill="freeze"/>'
            f"</rect>"
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" '
        f'height="{height:.0f}" viewBox="0 0 {width:.2f} {height:.2f}" '
        f'role="img" aria-label="ASCII portrait">'
        f"<title>ASCII portrait ({total:.1f}s print, then frozen)</title>"
        f"<defs>{''.join(defs)}</defs>"
        f'<g font-family="{FONT_STACK}" font-size="{FONT_SIZE}" '
        f'fill="{colors["text"]}" font-weight="400">{"".join(body)}</g>'
        f"</svg>"
    )


def _arg(flag: str, default: str | None = None) -> str | None:
    argv = sys.argv
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv):
            return argv[i + 1]
    for item in argv:
        if item.startswith(flag + "="):
            return item.split("=", 1)[1]
    return default


def main() -> int:
    cfg = config.load()
    demo = "--demo" in sys.argv
    cols = int(_arg("--cols", str(cfg["ascii"]["cols"])) or 100)
    polarity = _arg("--polarity", cfg["ascii"].get("polarity", "ink")) or "ink"
    ramp = cfg["ascii"]["ramp"]
    out = Path(_arg("--out") or OUT)
    if not out.is_absolute():
        out = ROOT / out

    if demo or not SOURCE.exists():
        if not demo:
            print(f"[ascii] {SOURCE.name} not found - using the placeholder portrait")
            print("[ascii] (add a photo: python scripts/prep_photo.py your-photo.jpg)")
        img = placeholder_image(cfg["name"])
    else:
        img = Image.open(SOURCE)

    rows = image_to_rows(img, cols, ramp, polarity)
    svg = build_svg(rows, cols, cfg["colors"])
    out.write_text(svg, encoding="utf-8")

    non_blank = sum(1 for r in rows if r.strip())
    print(f"[ascii] wrote {out.relative_to(ROOT)}  grid={cols}x{len(rows)}  rows={non_blank}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
