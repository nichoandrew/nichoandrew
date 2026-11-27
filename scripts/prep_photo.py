"""Prepare a photo for ASCII conversion. Run once per photo.

    python scripts/prep_photo.py source-photo.jpg

A 100-column ASCII grid is brutally low resolution: the face has to fill the
frame or it collapses into a blob. So this runs four steps:

  1. find the face (OpenCV Haar cascade) and crop head + shoulders around it
  2. cut the subject out -- rembg if installed, otherwise GrabCut seeded by
     that face box, which is far more reliable than a blind centre rectangle
  3. composite onto pure white so the background maps to the space glyph
  4. CLAHE, because a flatly-lit face has no highlights left at 100 columns

Writes source-prepped.png at the repo root. That file is gitignored -- the
committed artefact is portrait.svg, produced by make_ascii_svg.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "source-prepped.png"

# Width / height. Slightly wider than 4:5 so the portrait ends up roughly the
# same height as the info card beside it (they sit in two table columns).
TARGET_ASPECT = 0.95

# Bright skin sits near 255 after CLAHE. The ASCII renderer treats >= 250 as
# background, so cap the subject just under that or the forehead becomes a hole.
HIGHLIGHT_CEIL = 246


def detect_face(img: Image.Image) -> tuple[int, int, int, int] | None:
    """Largest frontal face as (x, y, w, h), or None."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    bgr = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    cascade = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
    if len(faces) == 0:
        return None
    return tuple(int(v) for v in max(faces, key=lambda f: f[2] * f[3]))


def head_crop(img: Image.Image, face) -> tuple[Image.Image, tuple[int, int, int, int] | None]:
    """Crop head + shoulders around the face, padding outside the frame."""
    if face is None:
        return img.convert("RGBA"), None

    fx, fy, fw, fh = face
    crop_w = int(fw * 2.6)
    crop_h = int(crop_w / TARGET_ASPECT)
    left = int(fx + fw / 2 - crop_w / 2)
    # Anchor to the top of the face box, not its centre: hairline needs headroom,
    # and the cascade box starts below the hair.
    top = int(fy - fh * 0.75)

    canvas = Image.new("RGBA", (crop_w, crop_h), (0, 0, 0, 0))
    canvas.paste(img.convert("RGBA"), (-left, -top))
    box = (fx - left, fy - top, fw, fh)
    print(f"[prep] face {fw}x{fh} -> crop {crop_w}x{crop_h}")
    return canvas, box


def drop_background(img: Image.Image, face) -> Image.Image:
    try:
        from rembg import remove
    except ImportError:
        print("[prep] rembg not installed - using OpenCV GrabCut")
        return grabcut_subject(img, face)
    return remove(img)


def grabcut_subject(img: Image.Image, face) -> Image.Image:
    """GrabCut seeded by the face box instead of a blind centre rectangle.

    The face is marked definite foreground, the outer border definite
    background, everything else "probably". Without the face seed GrabCut
    happily eats half of a cheek on a high-contrast studio portrait.
    """
    try:
        import cv2
        import numpy as np
    except ImportError:
        print("[prep] opencv not installed either - keeping the background")
        return img.convert("RGBA")

    rgb = img.convert("RGB")
    bgr = cv2.cvtColor(np.asarray(rgb), cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]

    mask = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    border = max(2, int(min(w, h) * 0.01))
    mask[:border, :] = cv2.GC_BGD
    mask[-border:, :] = cv2.GC_BGD
    mask[:, :border] = cv2.GC_BGD
    mask[:, -border:] = cv2.GC_BGD

    if face is not None:
        fx, fy, fw, fh = face
        # Shrink slightly: the cascade box is looser than the actual face.
        pad_x, pad_y = int(fw * 0.10), int(fh * 0.10)
        x0, y0 = max(0, fx + pad_x), max(0, fy + pad_y)
        x1, y1 = min(w, fx + fw - pad_x), min(h, fy + fh - pad_y)
        if x1 > x0 and y1 > y0:
            mask[y0:y1, x0:x1] = cv2.GC_FGD

    rect = (border + 1, border + 1, w - 2 * border - 2, h - 2 * border - 2)
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    cv2.grabCut(bgr, mask, rect, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)

    alpha = np.where((mask == cv2.GC_BGD) | (mask == cv2.GC_PR_BGD), 0, 255).astype("uint8")
    alpha = cv2.GaussianBlur(alpha, (7, 7), 0)  # soften the cut so glyphs stay smooth
    return Image.fromarray(np.dstack([np.asarray(rgb), alpha]), "RGBA")


def crop_to_subject(img: Image.Image) -> Image.Image:
    """Trim to the alpha bounding box, with a little breathing room."""
    bbox = img.getchannel("A").getbbox()
    if not bbox:
        return img
    left, top, right, bottom = bbox
    pad = int(max(img.size) * 0.03)
    return img.crop(
        (
            max(0, left - pad),
            max(0, top - pad),
            min(img.width, right + pad),
            min(img.height, bottom + pad),
        )
    )


def fit_aspect(img: Image.Image, aspect: float) -> Image.Image:
    """Centre-crop to the target aspect ratio, biased slightly upward for faces."""
    w, h = img.size
    if w / h > aspect:
        new_w = max(1, int(h * aspect))
        left = (w - new_w) // 2
        return img.crop((left, 0, left + new_w, h))
    new_h = max(1, int(w / aspect))
    top = max(0, (h - new_h) // 2 - int(h * 0.05))
    return img.crop((0, top, w, min(h, top + new_h)))


def composite_on_white(img: Image.Image) -> tuple[Image.Image, Image.Image]:
    """Flatten transparency onto white, then go grayscale.

    Returns the grayscale image plus the subject mask (255 = subject), which
    tune_tones needs in order to treat background and subject differently.
    """
    mask = img.getchannel("A")
    if img.mode == "RGBA":
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        img = Image.alpha_composite(bg, img)
    return img.convert("L"), mask


def tune_tones(
    gray: Image.Image,
    mask: Image.Image,
    ceiling: int = HIGHLIGHT_CEIL,
) -> Image.Image:
    """Keep the subject just below pure white, and force the background to it.

    The ASCII renderer treats >= BG_CUTOFF as background, so anything the
    subject genuinely bright must stay a hair under that threshold or a lit
    forehead turns into a hole. The background is set to 255 exactly so it is
    always blank.
    """
    try:
        import numpy as np
    except ImportError:
        return gray

    arr = np.asarray(gray).astype(np.float32)
    subject = np.asarray(mask) > 127
    arr[~subject] = 255.0  # background must stay blank whatever CLAHE did
    arr[subject] = np.minimum(arr[subject], ceiling)
    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))


def boost_contrast(gray: Image.Image) -> Image.Image:
    """CLAHE: local, adaptive contrast. This is the step that makes a face readable."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        print("[prep] opencv not installed - falling back to a global autocontrast")
        return ImageOps.autocontrast(gray, cutoff=1)
    clahe = cv2.createCLAHE(clipLimit=3.2, tileGridSize=(8, 8))
    return Image.fromarray(clahe.apply(np.asarray(gray)))


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2

    src = Path(sys.argv[1]).expanduser()
    if not src.exists():
        print(f"[prep] no such file: {src}")
        return 1

    img = Image.open(src)
    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")

    img = img.convert("RGB")
    face = detect_face(img)
    if face is None:
        print("[prep] no face found - using the whole frame; crop manually if this looks wrong")

    img, face = head_crop(img, face)
    img = drop_background(img, face)
    img = crop_to_subject(img)
    img = fit_aspect(img, TARGET_ASPECT)
    gray, mask = composite_on_white(img)
    gray = boost_contrast(gray)
    gray = tune_tones(gray, mask)

    if gray.width > 1400:
        gray = gray.resize((1400, round(gray.height * 1400 / gray.width)), Image.LANCZOS)

    gray.save(OUT)
    print(f"[prep] wrote {OUT.relative_to(ROOT)}  ({gray.width}x{gray.height})")
    print("[prep] next: python scripts/make_ascii_svg.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
