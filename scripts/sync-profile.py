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
import math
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


def picture(asset, alt, href):
    mobile = f"https://raw.githubusercontent.com/sngmng6506/sngmng6506/main/assets/{asset}-mobile.svg?v=4"
    return (f'<a href="{href}"><picture>'
            f'<source media="(max-width: 560px), (min-width: 768px) and (max-width: 960px)" srcset="{mobile}">'
            f'<img src="assets/{asset}.svg?v=4" alt="{html.escape(alt, quote=True)}" width="100%">'
            '</picture></a>')


def summary(data, views):
    name, role, focus, _, entries = data
    identity = f"{name} — {role} — {focus}"
    career = " / ".join(
        f'{e["institution"]} · {e["qualifier"]} · {e["dates"]}' for e in entries
    )
    return "\n".join([
        START,
        "<p>" + picture("profile-header", identity, SITE) + "<br>",
        '<a href="https://sngmng6506.github.io/">Website</a>&ensp;·&ensp;'
        '<a href="https://lifes-ng.tistory.com/">Tistory</a>&ensp;·&ensp;'
        '<a href="https://velog.io/@sngmng6506/posts">Velog</a>&ensp;·&ensp;'
        '<a href="https://www.linkedin.com/in/sangmyeong-lee-a6a202268/">LinkedIn</a></p>',
        "",
        picture("career-timeline", career, SITE + "#timeline"),
        "",
        "<details>",
        "<summary>Writing activity &amp; profile views</summary>",
        "",
        picture("writing-activity", "Monthly posts by blog", SITE + "#writing-activity"),
        "",
        views,
        "",
        "</details>",
        END,
    ])


def svg_start(width, height, title):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{html.escape(title)}</title>',
        """<style>
        text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;fill:#1f2933}
        .name{font-weight:650;letter-spacing:-.7px}
        .muted{fill:#596777}.accent{fill:#226c89}.line{stroke:#d7dfe6}
        .mesh{stroke:#276886;fill:none;stroke-linejoin:round}
        @media(prefers-color-scheme:dark){
          text{fill:#e6edf3}.muted{fill:#a7b4c2}.accent{fill:#81c8dc}
          .line{stroke:#303943}.mesh{stroke:#83cbdf}
        }</style>""",
    ]


def surface():
    # Project a pair of smooth peaks onto a small isometric grid.
    def point(u, v):
        z = (76 * math.exp(-((u - .39)**2 / .037 + (v - .49)**2 / .061))
             + 44 * math.exp(-((u - .74)**2 / .021 + (v - .31)**2 / .048)))
        return f"{(155 + 169*u - 146*v):.1f},{(53 + 41*u + 57*v - z):.1f}"

    paths = []
    for direction in range(2):
        for i in range(19):
            t = i / 18
            pts = [point(t, j / 48) if direction else point(j / 48, t)
                   for j in range(49)]
            paths.append(f'<path opacity="{.26 if direction else .72}" d="M{" ".join(pts)}"/>')
    return '<g class="mesh" stroke-width="1.18">' + "\n".join(paths) + "</g>"


def header(data, mobile=False):
    name, role, focus, _, _ = data
    width, height = (360, 88) if mobile else (840, 100)
    svg = svg_start(width, height, f"{name} · {role} · {focus}")
    transform = "translate(263 0) scale(.29)" if mobile else "translate(636 -7) scale(.625)"
    svg.extend([
        f'<g transform="{transform}">{surface()}</g>',
        f'<text class="name" x="0" y="{28 if mobile else 34}" font-size="{26 if mobile else 34}">{html.escape(name)}</text>',
        f'<text class="accent" x="1" y="{56 if mobile else 65}" font-size="{16 if mobile else 18}" font-weight="600">{html.escape(role)}</text>',
        f'<text class="muted" x="1" y="{79 if mobile else 90}" font-size="{14 if mobile else 16}">{html.escape(focus)}</text>',
        "</svg>",
    ])
    return "\n".join(svg) + "\n"


def career_timeline(entries, mobile=False):
    width, spacing = (360, 58) if mobile else (840, 42)
    height = (14 if mobile else 12) + spacing * len(entries)
    svg = svg_start(width, height, "Work and education")
    svg.append(f'<path class="line" d="M0 1H{width} M0 {height-1}H{width}"/>')
    first = 25 if mobile else 27
    svg.append(f'<path class="line" d="M7 {first}v{(len(entries)-1)*spacing}" stroke-width="1.5"/>')
    for i, entry in enumerate(entries):
        y = first + i * spacing
        active = entry["dates"].endswith("Present")
        if active:
            svg.append(f'<circle class="accent" cx="7" cy="{y}" r="7" opacity=".13"/>')
        svg.append(f'<circle class="{"accent" if active else "muted"}" cx="7" cy="{y}" r="{3.8 if active else 2.8}"/>')
        svg.append(f'<text x="24" y="{y+5}" font-size="16" font-weight="600">{html.escape(entry["institution"])}</text>')
        sub_x, sub_y = (24, y+26) if mobile else (380, y+5)
        svg.append(f'<text class="muted" x="{sub_x}" y="{sub_y}" font-size="{14 if mobile else 15}">{html.escape(entry["qualifier"])}</text>')
        svg.append(f'<text class="muted" text-anchor="end" x="{width-3}" y="{sub_y}" font-size="{14 if mobile else 15}" style="font-variant-numeric:tabular-nums">{html.escape(entry["dates"])}</text>')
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
    width, height = (360, 200) if mobile else (840, 212)
    left, right, baseline, plot_height = 3, width - 3, height - 30, height - 112
    step = (right - left) / len(months)
    bar_width = min(42, step * 0.64)
    colors = {"tistory": "#307b96", "velog": "#90b8c6"}
    latest_month = dt.date(last // 12, last % 12 + 1, 1)
    first_month = dt.date(first // 12, first % 12 + 1, 1)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Monthly writing activity</title>',
        f'<desc id="desc">{total} recorded posts, {first_month:%Y-%m} to {latest_month:%Y-%m}; '
        f'{totals["tistory"]} Research Notes and {totals["velog"]} Engineering Notes.</desc>',
        '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;fill:#596777}'
        '@media(prefers-color-scheme:dark){text{fill:#adbac7}}</style>',
        f'<text x="2" y="23" font-size="16" font-weight="600">{total} posts</text>',
        f'<text x="{right}" y="23" font-size="{13 if mobile else 14}" text-anchor="end">{first_month:%Y-%m} – {latest_month:%Y-%m}</text>',
        f'<circle cx="7" cy="47" r="4" fill="{colors["tistory"]}"/>',
        f'<text x="18" y="52" font-size="{13 if mobile else 14}">Research Notes · {totals["tistory"]}</text>',
        f'<circle cx="{164 if mobile else 190}" cy="47" r="4" fill="{colors["velog"]}"/>',
        f'<text x="{175 if mobile else 201}" y="52" font-size="{13 if mobile else 14}">Engineering Notes · {totals["velog"]}</text>',
        f'<path d="M{left} {baseline}H{right}" stroke="#8c959f" stroke-opacity=".4"/>',
    ]
    stride = max(1, math.ceil((41 if mobile else 44) / step))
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
        if n and step >= 23:
            lines.append(f'<text x="{x:.2f}" y="{y-7:.2f}" font-size="{13 if mobile else 14}" text-anchor="middle">{n}</text>')
        if i % stride == 0:
            tick = min(max(x, 17), width - 17)
            lines.append(f'<text x="{tick:.2f}" y="{baseline+21}" font-size="{13 if mobile else 14}" text-anchor="middle">{MONTHS[month_no]}</text>')
        lines.append("</g>")
    return "\n".join([*lines, "</svg>", ""])


def refresh(root, home, snapshot, today):
    readme = root / "README.md"
    old = readme.read_text(encoding="utf-8")
    data = portfolio(home)
    view_pattern = r"<!-- daily-repository-views -->.*?<!-- /daily-repository-views -->"
    views = re.search(view_pattern, old, re.S)
    if not views:
        raise ValueError("Missing managed view counter")
    block = summary(data, views.group(0))
    old = re.sub(view_pattern, "", old, flags=re.S).rstrip() + "\n"
    image = chart(snapshot, today)
    banner = header(data)
    timeline = career_timeline(data[-1])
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
    (asset.parent / "career-timeline-mobile.svg").write_text(career_timeline(data[-1], mobile=True), encoding="utf-8")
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
