#!/usr/bin/env python3
"""Refresh the profile summary and writing chart from the public portfolio.

No extra dependencies or credentials are required. If an upstream fetch fails,
leave the last successful summary/chart in place.
"""
import argparse
import collections
import datetime as dt
import html
import json
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

SITE = "https://sngmng6506.github.io/"
RAW = "https://raw.githubusercontent.com/sngmng6506/sngmng6506.github.io/main/"
START = "<!-- portfolio-summary -->"
END = "<!-- /portfolio-summary -->"
SEOUL = dt.timezone(dt.timedelta(hours=9))
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def fetch(url):
    with urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "profile-summary/1.0"}),
        timeout=20,
    ) as response:
        return response.read().decode("utf-8")


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", value)).split())


def match(pattern, source):
    result = re.search(pattern, source, re.S)
    if not result:
        raise ValueError("Portfolio markup changed")
    return result.group(1)


def escape_md(value):
    return re.sub(r"([\\\[\]*_`])", r"\\\1", value)


def summary(home):
    name = plain(match(r"<h1[^>]*>(.*?)</h1>", home))
    role = plain(match(r'<p class="role">(.*?)</p>', home))
    focus = plain(match(r'<p class="focus-line">(.*?)</p>', home))
    timeline = match(r'<ul class="st-fallback">(.*?)</ul>', home)
    entries = []
    employer = None
    for kind, target, title, dates in re.findall(
        r'<li>\s*(Work|Education):\s*<a href="([^"]+)">(.*?)</a>\s*\((.*?)\)\s*</li>',
        timeline, re.S,
    ):
        label = plain(title)
        qualifier, sep, institution = label.partition(", ")
        if not sep:
            raise ValueError("Timeline entry lacks institution")
        if kind == "Work" and "Present" in dates:
            employer = institution
        url = urljoin(SITE, html.unescape(target))
        entries.append(
            f"- **[{escape_md(institution)}]({url})** · {escape_md(qualifier)} · {escape_md(plain(dates))}"
        )
    if not all((name, role, focus, employer)) or not entries:
        raise ValueError("Portfolio summary incomplete")
    return "\n".join([
        START,
        f"# {escape_md(name)}",
        "",
        f"**{escape_md(role)} @ {escape_md(employer)}**",
        "",
        escape_md(focus),
        "",
        "[Website](https://sngmng6506.github.io/) · "
        "[Research Notes](https://lifes-ng.tistory.com/) · "
        "[Engineering Notes](https://velog.io/@sngmng6506/posts) · "
        "[LinkedIn](https://www.linkedin.com/in/sangmyeong-lee-a6a202268/)",
        "",
        "## Timeline",
        "",
        *entries,
        "",
        "## Writing Activity",
        "",
        "[![Monthly posts from Research Notes and Engineering Notes](assets/writing-activity.svg)]"
        "(https://sngmng6506.github.io/#writing-activity)",
        "",
        "## Profile Views",
        "",
        END,
    ])


def chart(snapshot, today):
    posts = snapshot["posts"]
    counts = collections.Counter()
    for post in posts:
        source = post["source"]
        if source not in ("tistory", "velog"):
            raise ValueError("Unknown blog source")
        date = dt.datetime.fromisoformat(post["date"].replace("Z", "+00:00"))
        if date.tzinfo is None:
            raise ValueError("Missing timezone")
        date = date.astimezone(SEOUL).date()
        if date <= today:
            counts[(date.year * 12 + date.month - 1, source)] += 1
    if not counts:
        raise ValueError("Empty blog snapshot")
    first = min(key[0] for key in counts)
    last = today.year * 12 + today.month - 1
    months = list(range(first, last + 1))
    sources = ("tistory", "velog")
    max_count = max(sum(counts[m, source] for source in sources) for m in months)
    total = sum(counts.values())
    totals = {source: sum(counts[m, source] for m in months) for source in sources}
    width, height = 720, 174
    left, right, baseline, plot_height = 16, 704, 140, 80
    step = (right - left) / len(months)
    bar_width = min(32, step * 0.65)
    colors = {"tistory": "#e16b32", "velog": "#159a78"}
    latest_month = dt.date(last // 12, last % 12 + 1, 1)
    first_month = dt.date(first // 12, first % 12 + 1, 1)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Monthly writing activity</title>',
        f'<desc id="desc">{total} recorded posts, {first_month:%Y-%m} to {latest_month:%Y-%m}; '
        f'{totals["tistory"]} Research Notes and {totals["velog"]} Engineering Notes.</desc>',
        '<style>text{font-family:system-ui,-apple-system,BlinkMacSystemFont,sans-serif;fill:#57606a}'
        '@media(prefers-color-scheme:dark){text{fill:#adbac7}}</style>',
        f'<text x="16" y="16" font-size="12" font-weight="600">{total} recorded posts</text>',
        f'<text x="704" y="16" font-size="10" text-anchor="end">{first_month:%Y-%m} – {latest_month:%Y-%m}</text>',
        f'<circle cx="19" cy="31" r="4" fill="{colors["tistory"]}"/>',
        f'<text x="29" y="35" font-size="10">Research Notes · {totals["tistory"]}</text>',
        f'<circle cx="185" cy="31" r="4" fill="{colors["velog"]}"/>',
        f'<text x="195" y="35" font-size="10">Engineering Notes · {totals["velog"]}</text>',
        f'<path d="M{left} {baseline}H{right}" stroke="#8c959f" stroke-opacity=".4"/>',
    ]
    stride = max(1, (len(months) + 11) // 12)
    for i, month in enumerate(months):
        year, month_no = divmod(month, 12)
        x = left + step * (i + 0.5)
        y = baseline
        n = sum(counts[month, source] for source in sources)
        lines.append(f'<g><title>{year}-{month_no + 1:02}: {n} recorded posts</title>')
        for source in reversed(sources):
            count = counts[month, source]
            if count:
                h = plot_height * count / max_count
                y -= h
                lines.append(
                    f'<rect x="{x-bar_width/2:.2f}" y="{y:.2f}" width="{bar_width:.2f}" '
                    f'height="{h:.2f}" rx="1" fill="{colors[source]}"/>'
                )
        if n and step >= 28:
            lines.append(f'<text x="{x:.2f}" y="{y-4:.2f}" font-size="10" text-anchor="middle">{n}</text>')
        if i % stride == 0 or (month_no == 0 and step >= 32):
            lines.append(f'<text x="{x:.2f}" y="153" font-size="10" text-anchor="middle">{MONTHS[month_no]}</text>')
            if month_no == 0 or i == 0:
                lines.append(f'<text x="{x:.2f}" y="166" font-size="9" text-anchor="middle">{year}</text>')
        lines.append("</g>")
    return "\n".join([*lines, "</svg>", ""])


def refresh(root, home, snapshot, today):
    readme = root / "README.md"
    old = readme.read_text(encoding="utf-8")
    block = summary(home)
    image = chart(snapshot, today)
    pattern = re.escape(START) + r".*?" + re.escape(END)
    if re.search(pattern, old, re.S):
        new = re.sub(pattern, lambda _: block, old, count=1, flags=re.S)
    elif old.strip():
        # On first installation, remove the standalone website URL only.
        old = re.sub(r"(?m)^https://sngmng6506\.github\.io/\s*$", "", old, count=1)
        new = block + "\n\n" + old.strip() + "\n"
    else:
        new = block + "\n"
    asset = root / "assets" / "writing-activity.svg"
    asset.parent.mkdir(parents=True, exist_ok=True)
    asset.write_text(image, encoding="utf-8")
    readme.write_text(new, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--home", type=Path)
    parser.add_argument("--posts", type=Path)
    args = parser.parse_args()
    try:
        home = args.home.read_text(encoding="utf-8") if args.home else fetch(RAW + "index.html")
        raw = args.posts.read_text(encoding="utf-8") if args.posts else fetch(RAW + "assets/posts.json")
        refresh(args.root, home, json.loads(raw), dt.datetime.now(SEOUL).date())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Portfolio summary refresh failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
