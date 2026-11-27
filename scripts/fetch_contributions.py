"""Scrape the public contribution calendar into data/contributions.json.

    python scripts/fetch_contributions.py            # username from config.json
    python scripts/fetch_contributions.py someuser   # override

No token, no GraphQL. GitHub serves the calendar as plain HTML at

    https://github.com/users/<username>/contributions

-- the same fragment the profile page embeds. The catch: that endpoint has no
contract, so if GitHub changes its markup this parser breaks. It fails loudly
instead of silently writing an empty calendar.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "contributions.json"
URL = "https://github.com/users/{username}/contributions"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; profile-readme-bot/1.0; +https://github.com)",
    "Accept": "text/html",
}

COUNT_RE = re.compile(r"(\d[\d,]*)\s+contribution", re.I)
TOTAL_RE = re.compile(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", re.I)


def fetch(username: str, attempts: int = 3) -> str:
    for attempt in range(1, attempts + 1):
        try:
            res = requests.get(URL.format(username=username), headers=HEADERS, timeout=30)
            res.raise_for_status()
            return res.text
        except requests.RequestException as exc:
            if attempt == attempts:
                raise SystemExit(f"[fetch] failed after {attempts} attempts: {exc}") from exc
            wait = 2 ** attempt
            print(f"[fetch] attempt {attempt} failed ({exc}); retrying in {wait}s")
            time.sleep(wait)
    raise AssertionError("unreachable")


def parse(html: str) -> tuple[list[dict], int | None]:
    soup = BeautifulSoup(html, "html.parser")

    tip_text = {}
    for tip in soup.find_all("tool-tip"):
        target = tip.get("for")
        if target:
            tip_text[target] = tip.get_text(" ", strip=True)

    cells = soup.select("[data-date][data-level]")
    days: list[dict] = []
    for cell in cells:
        raw_date = cell.get("data-date")
        if not raw_date:
            continue
        try:
            level = int(cell.get("data-level") or 0)
        except ValueError:
            level = 0

        blob = (
            tip_text.get(cell.get("id", ""))
            or cell.get_text(" ", strip=True)
            or cell.get("aria-label", "")
        )
        match = COUNT_RE.search(blob)
        count = int(match.group(1).replace(",", "")) if match else 0
        days.append({"date": raw_date, "count": count, "level": min(level, 4)})

    days.sort(key=lambda d: d["date"])

    total = None
    match = TOTAL_RE.search(soup.get_text(" ", strip=True))
    if match:
        total = int(match.group(1).replace(",", ""))

    return days, total


def streaks(days: list[dict]) -> tuple[int, int]:
    """(current streak, longest streak). A day with no contributions breaks it."""
    current = 0
    start = 0
    if days and days[-1]["count"] == 0:
        start = 1  # today may simply not have happened yet
    for day in reversed(days[: len(days) - start]):
        if day["count"] > 0:
            current += 1
        else:
            break

    longest = run = 0
    for day in days:
        run = run + 1 if day["count"] > 0 else 0
        longest = max(longest, run)
    return current, longest


def main() -> int:
    cfg = config.load()
    username = sys.argv[1] if len(sys.argv) > 1 else cfg["username"]

    if username in ("", "YOUR_USERNAME"):
        print("[fetch] set \"username\" in scripts/config.json first")
        return 2

    html = fetch(username)
    days, total = parse(html)

    if not days:
        raise SystemExit(
            "[fetch] parsed 0 contribution cells. GitHub probably changed its markup; "
            "inspect the page and update the selectors in parse()."
        )

    current, longest = streaks(days)
    best = max(days, key=lambda d: d["count"])

    monthly: dict[str, int] = defaultdict(int)
    for day in days:
        monthly[day["date"][:7]] += day["count"]

    payload = {
        "username": username,
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "calendarStart": days[0]["date"],
        "calendarEnd": days[-1]["date"],
        "total": total if total is not None else sum(d["count"] for d in days),
        "activeDays": sum(1 for d in days if d["count"] > 0),
        "stats": {
            "currentStreak": current,
            "longestStreak": longest,
            "bestDay": {"date": best["date"], "count": best["count"]},
            "monthly": dict(sorted(monthly.items())),
        },
        "days": days,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    span = f"{days[0]['date']} .. {days[-1]['date']}"
    print(f"[fetch] {username}: {payload['total']} contributions over {len(days)} days ({span})")
    print(f"[fetch] streak {current} / longest {longest} -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
