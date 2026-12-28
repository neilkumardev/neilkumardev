#!/usr/bin/env python3
"""Render a tiny, data-driven night city and update a curated public project log."""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H = 640, 205
WEEKS = 52
START_MARKER = "<!-- lately:start -->"
END_MARKER = "<!-- lately:end -->"
REPO_PATTERN = re.compile(r"[A-Za-z0-9_.-]+\Z")
USER_PATTERN = re.compile(r"[A-Za-z0-9-]+\Z")
QUERY = """
query ($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


@dataclass(frozen=True)
class Week:
    start: date
    days: tuple[int | None, ...]

    @property
    def total(self) -> int:
        return sum(v or 0 for v in self.days)


def sunday(d: date) -> date:
    return d - timedelta(days=(d.weekday() + 1) % 7)


def date_range(today: date) -> tuple[date, date]:
    return sunday(today) - timedelta(weeks=WEEKS - 1), today


def to_weeks(counts: dict[date, int], today: date) -> list[Week]:
    first, _ = date_range(today)
    result = []
    for w in range(WEEKS):
        start = first + timedelta(weeks=w)
        days = tuple(
            None if (day := start + timedelta(days=i)) > today
            else max(0, int(counts.get(day, 0)))
            for i in range(7)
        )
        result.append(Week(start, days))
    return result


def get_json(url: str, *, token: str | None = None, payload: dict | None = None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "neilkumardev-profile-refresh",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    with urlopen(Request(url, data=body, headers=headers), timeout=25) as response:
        return json.load(response)


def fetch_counts(username: str, token: str, today: date) -> dict[date, int]:
    first, _ = date_range(today)
    now = datetime.now(timezone.utc)
    last_instant = min(now, datetime.combine(today, datetime.max.time(), tzinfo=timezone.utc))
    data = get_json("https://api.github.com/graphql", token=token, payload={
        "query": QUERY,
        "variables": {
            "login": username,
            "from": f"{first.isoformat()}T00:00:00Z",
            "to": last_instant.isoformat()
        }
    })
    if data.get("errors"):
        raise RuntimeError("GitHub rejected the contribution-calendar request. Check token permissions or rerun later.")
    try:
        weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        counts = {
            date.fromisoformat(d["date"]): int(d["contributionCount"])
            for week in weeks for d in week["contributionDays"]
        }
    except (KeyError, TypeError, ValueError) as error:
        raise RuntimeError("Unexpected contribution-calendar response; previous artwork preserved.") from error
    if not counts:
        raise RuntimeError("Empty contribution-calendar response; previous artwork preserved.")
    return counts


def demo_counts(today: date) -> dict[date, int]:
    """Only for a clearly marked offline preview — never used by the workflow."""
    rng = random.Random(27)
    first, _ = date_range(today)
    data = {}
    for i in range((today - first).days + 1):
        d = first + timedelta(days=i)
        activity = (0.35 + 0.65 * (i / 364)) * (0.8 + 0.3 * math.sin(i / 19))
        data[d] = rng.randint(1, 14) if rng.random() < activity * 0.64 else 0
    return data


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def roof_height(total: int, weekly_max: int) -> int:
    """Log-scale weekly counts, keeping quiet weeks small but visible."""
    if total <= 0:
        return 15
    return 39 + round(70 * math.log1p(total) / math.log1p(max(1, weekly_max)))


def font(size=8):
    # Pillow's built-in scalable font is portable across runners.
    return ImageFont.load_default(size=size)


def render_city(weeks: list[Week], *, preview: bool = False) -> Image.Image:
    """Original pixel-art scene. Foreground geometry alone encodes GitHub activity."""
    if len(weeks) != WEEKS:
        raise ValueError(f"Expected {WEEKS} weeks")
    rng = random.Random(4322)
    img = Image.new("RGB", (W, H))
    p = img.load()
    # Midnight navy at the top, a muted coastal blue at the horizon.
    for y in range(H):
        s = y / (H - 1)
        base = lerp((7, 12, 26), (25, 43, 61), min(1, s * 1.15))
        for x in range(W):
            glow = max(0, 1 - abs(x - 405) / 410) * (max(0, 1 - abs(y - 100) / 120))
            n = rng.choice((-1, 0, 0, 0, 1))
            p[x, y] = tuple(max(0, min(255, c + round(glow * (2, 3, 5)[i]) + n)) for i, c in enumerate(base))

    draw = ImageDraw.Draw(img)
    # Small, fixed stars and a tiny moon. These are decoration, not data.
    for _ in range(105):
        x, y = rng.randrange(10, W - 10), rng.randrange(7, 92)
        light = rng.choice([(46, 58, 78), (61, 78, 103), (84, 103, 128), (133, 147, 165)])
        draw.point((x, y), fill=light)
    draw.ellipse((545, 18, 559, 32), fill=(171, 189, 208))
    draw.ellipse((550, 15, 563, 29), fill=(9, 17, 34))
    # Distant mountain layers, drawn independently of contributor counts.
    draw.polygon([(0, 118), (55, 109), (110, 97), (155, 103), (215, 90),
                  (259, 101), (310, 98), (363, 76), (390, 69), (422, 91),
                  (470, 104), (520, 92), (575, 111), (640, 95), (640, 161), (0, 161)],
                 fill=(18, 30, 49))
    draw.polygon([(0, 131), (67, 117), (120, 124), (187, 114), (250, 127),
                  (310, 116), (370, 125), (428, 108), (474, 118), (525, 109),
                  (590, 126), (640, 116), (640, 163), (0, 163)],
                 fill=(13, 24, 39))
    # Small distant waterfront, silhouettes explicitly decorative.
    for x in range(-3, W, 8):
        h = rng.randrange(6, 26)
        draw.rectangle((x, 159 - h, x + rng.randrange(4, 8), 161), fill=(16, 26, 39))
        if rng.random() < 0.25:
            draw.point((x + 2, 157 - h), fill=(70, 82, 92))
    # Seattle-inspired landmark (decorative silhouette, not a data point).
    tx = 43
    draw.polygon([(tx - 3, 157), (tx - 1, 65), (tx + 2, 65), (tx + 7, 157)],
                 fill=(7, 14, 25))
    draw.line((tx - 1, 66, tx - 7, 157), fill=(23, 38, 56), width=1)
    draw.ellipse((tx - 13, 57, tx + 13, 66), fill=(7, 14, 25))
    draw.line((tx - 10, 61, tx + 11, 61), fill=(114, 137, 158), width=1)
    draw.line((tx, 45, tx, 57), fill=(62, 78, 102), width=1)
    draw.point((tx, 44), fill=(181, 103, 92))

    # 52 foreground buildings = 52 weeks (oldest on the left).
    # The seven possible windows are ordered Sunday -> Saturday from top to bottom.
    ground = 162
    peak = max(1, max(w.total for w in weeks))
    reflections = []
    for i, week in enumerate(weeks):
        x = 64 + i * 10
        height = roof_height(week.total, peak)
        top = ground - height
        color = rng.choice([(9, 17, 28), (12, 21, 33), (14, 24, 36), (10, 19, 31)])
        draw.rectangle((x, top, x + 7, ground), fill=color)
        draw.line((x, top, x + 7, top), fill=(44, 57, 73))
        draw.line((x + 7, top + 1, x + 7, ground), fill=(7, 13, 22))
        if week.total == 0:
            continue
        if height > 83:
            draw.line((x + 4, top - 4, x + 4, top), fill=(91, 104, 116))
        for day_index, count in enumerate(week.days):
            if not count:
                continue
            y = top + 5 + day_index * 5
            if y >= ground - 1:
                continue
            strength = min(1.0, 0.28 + math.log1p(count) / math.log(18) * 0.72)
            col = lerp((112, 155, 184), (240, 211, 156), strength)
            draw.rectangle((x + 2, y, x + 4, y + 1), fill=col)
            reflections.append((x + 3, col))
    # Waterfront, glints and very restrained reflections.
    draw.rectangle((0, ground + 1, W, ground + 3), fill=(6, 12, 23))
    draw.line((0, ground + 3, W, ground + 3), fill=(32, 48, 66))
    for y in range(ground + 4, H):
        t = (y - ground) / (H - ground)
        draw.line((0, y, W, y), fill=lerp((14, 27, 45), (6, 12, 23), t))
    for x, col in reflections:
        y = ground + rng.randint(6, 31)
        length = rng.choice((1, 2, 3, 5))
        dim = lerp((12, 25, 39), col, rng.uniform(0.12, 0.25))
        draw.line((x - length // 2, y, x + length // 2, y), fill=dim)
    # A quiet, useful label. Never disguise sample data as actual contributions.
    draw.text((13, 12), "after dark", fill=(211, 221, 232), font=font(11))
    draw.text((13, 25), "52 WEEKS OF MAKING THINGS", fill=(109, 132, 155), font=font(7))
    label = "DEMO / NOT LIVE" if preview else f"{sum(w.total for w in weeks):,} CONTRIBUTIONS"
    draw.text((W - 13, H - 10), label, fill=(112, 136, 160), font=font(7), anchor="rs")
    return img.resize((W * 2, H * 2), Image.Resampling.NEAREST)


def public_updates(username: str, repo_configs: list[dict]) -> list[tuple[str, str, str]]:
    """Read public-only endpoint without authentication, then check visibility."""
    rows = []
    for config in repo_configs:
        name = config["name"]
        label = config["label"]
        if not REPO_PATTERN.fullmatch(name) or not re.fullmatch(r"[a-zA-Z0-9 _.-]+", label):
            raise ValueError(f"Unsafe repo configuration: {name!r}")
        try:
            repo = get_json(f"https://api.github.com/repos/{quote(username, safe='')}/{quote(name, safe='')}")
        except HTTPError as error:
            if error.code == 404:  # A renamed/private/unavailable repository is omitted.
                continue
            raise
        if repo.get("private") is not False or repo.get("visibility", "public") != "public":
            continue
        if repo.get("owner", {}).get("login", "").lower() != username.lower():
            continue
        pushed = repo.get("pushed_at")
        if not pushed:
            continue
        d = datetime.fromisoformat(pushed.replace("Z", "+00:00")).date()
        url = f"https://github.com/{username}/{name}"
        rows.append((d.isoformat(), label, url))
    return sorted(rows, reverse=True)


def activity_section(rows: list[tuple[str, str, str]]) -> str:
    if not rows:
        return "nothing new on the public side for now."
    return "\n".join(
        f"- [{label}]({url}) — {date.fromisoformat(day).strftime('%b')} {date.fromisoformat(day).day}, {date.fromisoformat(day).year}"
        for day, label, url in rows[:5]
    )


def replace_activity(markdown: str, content: str) -> str:
    if markdown.count(START_MARKER) != 1 or markdown.count(END_MARKER) != 1:
        raise ValueError("README must have exactly one pair of lately markers.")
    before, rest = markdown.split(START_MARKER, 1)
    if END_MARKER not in rest:
        raise ValueError("README lately markers are out of order.")
    _, after = rest.split(END_MARKER, 1)
    return before + START_MARKER + "\n" + content + "\n" + END_MARKER + after


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="Render clearly marked sample art without network or README changes.")
    parser.add_argument("--today", type=date.fromisoformat, help="Override date for deterministic demo/testing.")
    args = parser.parse_args()
    today = args.today or datetime.now(timezone.utc).date()
    config = json.loads((ROOT / "profile.json").read_text())
    username = config["username"]
    if not USER_PATTERN.fullmatch(username):
        raise ValueError("Invalid GitHub username.")
    if args.demo:
        counts = demo_counts(today)
        rows = None
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise RuntimeError("GITHUB_TOKEN is required for live refresh. For offline design use --demo.")
        # Complete all network reads before modifying local files.
        counts = fetch_counts(username, token, today)
        rows = public_updates(username, config["activity_repos"])
    art = render_city(to_weeks(counts, today), preview=args.demo)
    readme = ROOT / "README.md"
    updated = None if rows is None else replace_activity(readme.read_text(), activity_section(rows))
    target = ROOT / "assets" / "after-dark.png"
    target.parent.mkdir(exist_ok=True)
    temp = target.with_suffix(".tmp.png")
    art.save(temp, format="PNG", optimize=True)
    temp.replace(target)
    if updated is not None:
        readme.write_text(updated, encoding="utf-8")
    print("Preview rendered." if args.demo else "Profile refreshed from GitHub.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, HTTPError, URLError) as e:
        print(f"Refresh failed: {e}", file=sys.stderr)
        sys.exit(1)
