"""Generate README.md and preview.html from config.json.

    python scripts/render_readme.py

Section headings are plain ("About", "Contributions", "Links") so the layout
stays readable; the terminal theme lives inside the SVGs themselves, where the
info card keeps the ``nichoandrew@github ~ $ neofetch`` title bar. Edit
scripts/config.json, then re-run this.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
PREVIEW = ROOT / "preview.html"

BADGES = {
    "linkedin": ("0A66C2", "linkedin", "LinkedIn"),
    "github": ("181717", "github", "GitHub"),
    "instagram": ("E4405F", "instagram", "Instagram"),
    "email": ("EA4335", "gmail", "Email"),
}


def badges(cfg: dict) -> str:
    links = cfg.get("links") or {}
    out = []
    for key, (color, logo, label) in BADGES.items():
        value = (links.get(key) or "").strip()
        if not value:
            continue
        if key == "email":
            href = f"mailto:{value}"
        elif value.startswith(("http://", "https://")):
            href = value
        else:
            href = f"https://{value}"  # bare "www.linkedin.com/in/x" would 404
        src = (
            f"https://img.shields.io/badge/{label}-{color}"
            f"?style=flat-square&logo={logo}&logoColor=white"
        )
        out.append(f'  <a href="{href}"><img src="{src}" alt="{label}" /></a>')
    return "\n".join(out)


def body(cfg: dict) -> str:
    return f"""<h3>About</h3>

<table>
  <tr>
    <td valign="top"><img src="https://raw.githubusercontent.com/nichoandrew/nichoandrew/main/portrait.svg?v=2" width="370" alt="ASCII portrait" /></td>
    <td valign="top"><img src="https://raw.githubusercontent.com/nichoandrew/nichoandrew/main/info-card.svg?v=2" width="490" alt="Info card" /></td>
  </tr>
</table>

<br><br>

<h3>Contributions</h3>

<img src="./contrib-heatmap.svg" width="860" alt="Contribution graph, last 53 weeks" />

<br>

<h3>Links</h3>

<p>
{badges(cfg)}
</p>"""


def readme(cfg: dict) -> str:
    return f'<div align="center">\n\n{body(cfg)}\n\n</div>\n'


def preview(cfg: dict) -> str:
    theme = cfg["colors"]
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8" />
<title>README preview</title>
<style>
  body {{ margin: 0; background: #0d1117; color: #e6edf3;
         font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }}
  .page {{ max-width: 900px; margin: 0 auto; padding: 32px 16px; }}
  .center {{ text-align: center; }}
  h3 {{ font-size: 1.25em; margin: 0 0 12px; }}
  code {{ background: rgba(110,118,129,.4); padding: .2em .4em; border-radius: 6px;
         font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 85%; }}
  table {{ margin: 0 auto; border-collapse: collapse; }}
  td {{ padding: 0; }}
  td img {{ display: block; }}
  p img {{ display: inline-block; margin: 0 3px; }}
  .hint {{ color: {theme["dim"]}; font-size: 12px; margin-top: 40px; }}
</style>
<div class="page">
  <div class="center">

{body(cfg)}

  </div>
  <p class="hint">preview.html is generated and gitignored. Edit scripts/config.json instead.</p>
</div>
</html>
"""


def main() -> int:
    cfg = config.load()
    if cfg["username"] in ("", "YOUR_USERNAME"):
        print("[readme] set \"username\" in scripts/config.json first")
        return 2
    README.write_text(readme(cfg), encoding="utf-8")
    PREVIEW.write_text(preview(cfg), encoding="utf-8")
    print(f"[readme] wrote {README.name} and {PREVIEW.name}  (prompt: {cfg['prompt']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
