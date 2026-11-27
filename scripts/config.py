"""Shared config loader.

Edit scripts/config.json -- never this file. Every generator reads from here so
the portrait, the info card and the README prompt stay consistent.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "scripts" / "config.json"

DEFAULTS: dict = {
    "username": "YOUR_USERNAME",
    "name": "Your Name",
    # Cosmetic only: the fake shell prompt in the section headings and the
    # info card's title bar. Leave it "" to derive "<username>@github".
    "prompt": "",
    "role": "Fullstack Developer",
    "now": "Building things",
    "prev": "Previously at Company",
    "stack": "TypeScript · React · Node · Python",
    "highlights": "Shipping daily",
    "contact": "",
    "links": {"github": "", "linkedin": "", "email": ""},
    # A snake that glides over the heatmap once. Set enabled=false to drop it.
    "snake": {"enabled": True, "segments": 8, "step_ms": 32, "loops": 1},
    "timezone": "UTC",
    "colors": {
        "text": "#8b949e",
        "accent": "#39d353",
        "key": "#58a6ff",
        "dim": "#484f58",
    },
    "ascii": {
        "cols": 100,
        # bright (sparse) -> dark (dense). The leading space clears the background.
        "ramp": " .`:-=+*cs#%@",
        # "ink" draws dark pixels with dense glyphs (hair glows, reads as ink on
        # paper). "positive" does the opposite (light skin glows).
        "polarity": "ink",
    },
}


def load() -> dict:
    """Load config.json, merged over the defaults (one level of nesting)."""
    cfg = json.loads(json.dumps(DEFAULTS))  # deep copy
    if CONFIG_PATH.exists():
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        for key, value in data.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key].update(value)
            else:
                cfg[key] = value

    # A blank prompt means "derive it": nichoandrew@github, not dev@github.
    if not cfg.get("prompt"):
        cfg["prompt"] = f"{cfg['username']}@github"
    return cfg
