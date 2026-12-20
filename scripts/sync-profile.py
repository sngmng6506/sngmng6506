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


def portfolio(home):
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
        qualifier, sep, institution = plain(title).partition(", ")
        if not sep:
            raise ValueError("Timeline entry lacks institution")
        if kind == "Work" and "Present" in dates:
            employer = institution
        entries.append(dict(kind=kind, institution=institution, qualifier=qualifier,
                            dates=plain(dates), url=urljoin(SITE, html.unescape(target))))
    if not all((name, role, focus, employer)) or not entries:
        raise ValueError("Portfolio summary incomplete")
    return name, role, focus, employer, entries


def summary(data):
    name, role, focus, employer, entries = data
    identity = html.escape(f"{name} — {role} @ {employer} — {focus}", quote=True)
    career = html.escape("; ".join(
        f'{e["institution"]}: {e["qualifier"]}, {e["dates"]}' for e in entries
    ), quote=True)
    return "\n".join([
        START,
        f'<a href="{SITE}"><picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/sngmng6506/sngmng6506/main/assets/profile-header-mobile.svg"><img src="assets/profile-header.svg" alt="{identity}" width="100%"></picture></a>',
        "",
        '<p align="center">',
        '<a href="https://sngmng6506.github.io/"><strong>Website ↗</strong></a> &nbsp;·&nbsp; '
        '<a href="https://lifes-ng.tistory.com/">Research Notes</a> &nbsp;·&nbsp; '
        '<a href="https://velog.io/@sngmng6506/posts">Engineering Notes</a> &nbsp;·&nbsp; '
        '<a href="https://www.linkedin.com/in/sangmyeong-lee-a6a202268/">LinkedIn</a>',
        '</p>',
        "",
        "## Timeline",
        "",
        f'<a href="{SITE}#timeline"><picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/sngmng6506/sngmng6506/main/assets/career-timeline-mobile.svg"><img src="assets/career-timeline.svg" alt="{career}" width="100%"></picture></a>',
        "",
        "## Writing Activity",
        "",
        f'<a href="{SITE}#writing-activity"><picture><source media="(max-width: 640px)" srcset="https://raw.githubusercontent.com/sngmng6506/sngmng6506/main/assets/writing-activity-mobile.svg"><img src="assets/writing-activity.svg" alt="Monthly posts from Research Notes and Engineering Notes" width="100%"></picture></a>',
        "",
        "## Profile Views",
        "",
        END,
    ])


def header(data, mobile=False):
    name, role, focus, employer, _ = data
    name, title, focus = map(html.escape, (name, f"{role} @ {employer}", focus))
    if mobile:
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="142" viewBox="0 0 480 142" role="img" aria-labelledby="title desc">
<title id="title">{name}</title><desc id="desc">{title}. {focus}.</desc>
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#152630"/><stop offset="1" stop-color="#193a41"/></linearGradient></defs>
<rect width="480" height="142" rx="10" fill="url(#bg)"/><rect x="20" y="22" width="4" height="98" rx="2" fill="#81dbbd"/>
<g font-family="system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif"><text x="36" y="56" font-size="32" font-weight="700" fill="#f4f8f7">{name}</text><text x="37" y="87" font-size="16" font-weight="550" fill="#dcece8">{title}</text><text x="37" y="112" font-size="14" fill="#a8d9ce">{focus}</text></g></svg>
"""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="864" height="162" viewBox="0 0 864 162" role="img" aria-labelledby="title desc">
<title id="title">{name}</title><desc id="desc">{title}. {focus}.</desc>
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#152630"/><stop offset="1" stop-color="#193a41"/></linearGradient>
  <linearGradient id="accent"><stop stop-color="#81dbbd"/><stop offset="1" stop-color="#e6b375"/></linearGradient>
  <pattern id="grid" width="26" height="26" patternUnits="userSpaceOnUse"><path d="M26 0H0V26" fill="none" stroke="#b8e0d8" stroke-opacity=".065"/></pattern>
  <clipPath id="clip"><rect width="864" height="162" rx="12"/></clipPath>
</defs>
<g clip-path="url(#clip)">
<rect width="864" height="162" fill="url(#bg)"/>
<rect x="618" width="246" height="162" fill="url(#grid)"/>
<g stroke="#82d9c0" fill="none" stroke-width="1.2">
<path d="M624 125C663 125 679 31 728 31S790 109 864 53" opacity=".42"/>
<path d="M624 136C672 136 687 57 728 57S796 122 864 76" opacity=".7"/>
<path d="M624 146C678 146 701 82 728 82S803 139 864 102" opacity=".42"/>
<path d="M728 12V150" stroke-dasharray="3 5" opacity=".3"/>
</g>
<g fill="#b7f6da"><circle cx="728" cy="31" r="3"/><circle cx="728" cy="57" r="3.5"/><circle cx="728" cy="82" r="3"/></g>
<rect x="30" y="29" width="4" height="100" rx="2" fill="url(#accent)"/>
<g font-family="system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif">
<text x="51" y="62" font-size="37" font-weight="700" fill="#f4f8f7">{name}</text>
<text x="52" y="96" font-size="18" font-weight="550" fill="#dcece8">{title}</text>
<text x="52" y="122" font-size="15" fill="#a8d9ce">{focus}</text>
</g></g></svg>
"""


def career_timeline(entries, today, mobile=False):
    def month(value):
        result = re.fullmatch(r"(\d{4})(?:\.(\d{2}))?", value.strip())
        if not result:
            raise ValueError("Unsupported timeline date")
        return int(result.group(1)) * 12 + int(result.group(2) or 1) - 1

    current = today.year * 12 + today.month
    rows = []
    for e in entries:
        start_text, end_text = e["dates"].split(" – ", 1)
        start = month(start_text)
        end = current if end_text == "Present" else month(end_text) + (1 if "." in end_text else 12)
        if end < start:
            raise ValueError("Invalid timeline date range")
        rows.append((e, start, end))
    first = min(start for _, start, _ in rows) // 12 * 12
    last = max(current, *(end for _, _, end in rows))
    width, height = (480, 34 + 78 * len(rows)) if mobile else (864, 31 + 55 * len(rows))
    left, right = (20, 460) if mobile else (347, 840)
    def point(m):
        return left + (right - left) * (m - first) / max(1, last - first)

    labels = html.escape("; ".join(f'{e["institution"]}: {e["qualifier"]}, {e["dates"]}' for e, _, _ in rows))
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Career and education timeline</title>', f'<desc id="desc">{labels}</desc>',
        '<style>text{font-family:system-ui,-apple-system,BlinkMacSystemFont,Segoe UI,sans-serif;fill:#24292f}.sub{fill:#57606a}.grid{stroke:#d0d7de}.track{fill:#f0f3f6}'
        '@media(prefers-color-scheme:dark){text{fill:#e6edf3}.sub{fill:#9da7b3}.grid{stroke:#30363d}.track{fill:#21262d}}</style>',
    ]
    step = max(1, ((last - first) // 12 + 5) // 6)
    for tick in range(first, last, step * 12):
        x = point(tick)
        svg.append(f'<text class="sub" x="{x:.1f}" y="16" font-size="12">{tick//12}</text>')
        svg.append(f'<path class="grid" d="M{x:.1f} 25V{height-11}" stroke-opacity=".65" stroke-dasharray="2 4"/>')
    for i, (e, start, end) in enumerate(rows):
        y = (46 + i * 78) if mobile else (51 + i * 55)
        color = "#e2844b" if e["kind"] == "Work" else ("#4f92ce" if i % 2 else "#43a78d")
        x1, x2 = point(start), point(end)
        title = html.escape(e["institution"])
        subtitle = html.escape(f'{e["qualifier"]} · {e["dates"]}')
        bar_y = y + 26 if mobile else y - 11
        label_size = 17 if mobile else 15
        sub_size = 14 if mobile else 12
        svg.extend([
            f'<circle cx="12" cy="{y-3}" r="4.5" fill="{color}"/>',
            f'<text x="25" y="{y}" font-weight="650" font-size="{label_size}">{title}</text>',
            f'<text class="sub" x="25" y="{y+18}" font-size="{sub_size}">{subtitle}</text>',
            f'<rect class="track" x="{left}" y="{bar_y}" width="{right-left}" height="12" rx="6"/>',
            f'<rect x="{x1:.1f}" y="{bar_y}" width="{max(3,x2-x1):.1f}" height="12" rx="6" fill="{color}"/>',
        ])
        if e["dates"].endswith("Present"):
            svg.append(f'<circle cx="{x2:.1f}" cy="{bar_y+6}" r="5" fill="{color}" stroke="#fff" stroke-width="1.5"/>')
    return "\n".join([*svg, "</svg>", ""])


def chart(snapshot, today, mobile=False):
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
    width, height = (480, 202) if mobile else (864, 202)
    left, right, baseline, plot_height = 20, width - 20, 169, 106
    step = (right - left) / len(months)
    bar_width = min(42, step * 0.64)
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
        f'<text x="20" y="21" font-size="16" font-weight="600">{total} recorded posts</text>',
        f'<text x="{right}" y="20" font-size="12" text-anchor="end">{first_month:%Y-%m} – {latest_month:%Y-%m}</text>',
        f'<circle cx="24" cy="39" r="5" fill="{colors["tistory"]}"/>',
        f'<text x="37" y="43" font-size="12">Research Notes · {totals["tistory"]}</text>',
        f'<circle cx="229" cy="39" r="5" fill="{colors["velog"]}"/>',
        f'<text x="242" y="43" font-size="12">Engineering Notes · {totals["velog"]}</text>',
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
                    f'height="{h:.2f}" rx="2" fill="{colors[source]}"/>'
                )
        if n and step >= 28:
            lines.append(f'<text x="{x:.2f}" y="{y-5:.2f}" font-size="12" text-anchor="middle">{n}</text>')
        if i % stride == 0 or (month_no == 0 and step >= 32):
            lines.append(f'<text x="{x:.2f}" y="183" font-size="12" text-anchor="middle">{MONTHS[month_no]}</text>')
            if month_no == 0 or i == 0:
                lines.append(f'<text x="{x:.2f}" y="197" font-size="10" text-anchor="middle">{year}</text>')
        lines.append("</g>")
    return "\n".join([*lines, "</svg>", ""])


def refresh(root, home, snapshot, today):
    readme = root / "README.md"
    old = readme.read_text(encoding="utf-8")
    data = portfolio(home)
    block = summary(data)
    image = chart(snapshot, today)
    banner = header(data)
    timeline = career_timeline(data[-1], today)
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
    (asset.parent / "profile-header.svg").write_text(banner, encoding="utf-8")
    (asset.parent / "career-timeline.svg").write_text(timeline, encoding="utf-8")
    (asset.parent / "profile-header-mobile.svg").write_text(header(data, mobile=True), encoding="utf-8")
    (asset.parent / "career-timeline-mobile.svg").write_text(career_timeline(data[-1], today, mobile=True), encoding="utf-8")
    (asset.parent / "writing-activity-mobile.svg").write_text(chart(snapshot, today, mobile=True), encoding="utf-8")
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
