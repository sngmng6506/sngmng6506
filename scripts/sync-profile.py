#!/usr/bin/env python3
"""Refresh the profile summary from the public portfolio.

No extra dependencies or credentials are required. If an upstream fetch fails,
leave the last successful summary in place.
"""
import argparse
import html
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

SITE = "https://sngmng6506.github.io/"
RAW = "https://raw.githubusercontent.com/sngmng6506/sngmng6506.github.io/main/"
START = "<!-- portfolio-summary -->"
END = "<!-- /portfolio-summary -->"

# Hand-written copy. Name, role and employer come from the portfolio.
INTERESTS = "interested in industrial AI and trustworthy machine learning"
LINKS = ('<a href="https://sngmng6506.github.io/">Website</a>&emsp;'
         '<a href="https://lifes-ng.tistory.com/">Research Notes</a>&emsp;'
         '<a href="https://velog.io/@sngmng6506/posts">Engineering Notes</a>&emsp;'
         '<a href="https://www.linkedin.com/in/sangmyeong-lee-a6a202268/">LinkedIn</a>')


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


def banner():
    """Static artwork from build-header.py; GitHub picks the file matching its own theme."""
    return (f'<a href="{SITE}"><picture>'
            '<source media="(prefers-color-scheme: dark)" srcset="assets/models-dark.svg">'
            '<img src="assets/models-light.svg" alt="Many different models that fit the same data points" width="100%">'
            '</picture></a>')


def summary(data, views):
    name, role, _, employer, _ = data
    return "\n".join([
        START,
        banner(),
        "",
        f"# {html.escape(name)}",
        "",
        f"{html.escape(role)} at {html.escape(employer)}, {INTERESTS}.",
        "",
        LINKS,
        "",
        "<details>",
        "<summary>Profile views</summary>",
        "",
        views,
        "",
        "</details>",
        END,
    ])


def refresh(root, home):
    readme = root / "README.md"
    old = readme.read_text(encoding="utf-8")
    data = portfolio(home)
    view_pattern = r"<!-- daily-repository-views -->.*?<!-- /daily-repository-views -->"
    views = re.search(view_pattern, old, re.S)
    if not views:
        raise ValueError("Missing managed view counter")
    block = summary(data, views.group(0))
    old = re.sub(view_pattern, "", old, flags=re.S).rstrip() + "\n"
    pattern = re.escape(START) + r".*?" + re.escape(END)
    if re.search(pattern, old, re.S):
        new = re.sub(pattern, lambda _: block, old, count=1, flags=re.S)
    elif old.strip():
        # On first installation, remove the standalone website URL only.
        old = re.sub(r"(?m)^https://sngmng6506\.github\.io/\s*$", "", old, count=1)
        new = block + "\n\n" + old.strip() + "\n"
    else:
        new = block + "\n"
    readme.write_text(new, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--home", type=Path)
    args = parser.parse_args()
    try:
        home = args.home.read_text(encoding="utf-8") if args.home else fetch(RAW + "index.html")
        refresh(args.root, home)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Portfolio summary refresh failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
