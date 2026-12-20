"""Record the Komarev counter and plot daily changes using KST sample dates."""
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USERNAME = "sngmng6506"
KST = timezone(timedelta(hours=9))
DAYS = 90
HISTORY = Path("views/history.json")
GRAPH = Path("views/daily.svg")


def fetch_total() -> int:
    url = f"https://komarev.com/ghpvc/?username={USERNAME}"
    req = urllib.request.Request(url, headers={"User-Agent": f"{USERNAME}-profile-views"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        svg = resp.read().decode("utf-8", "replace")
    numbers = [
        int(re.sub(r"[,\s]", "", t))
        for t in re.findall(r">\s*([0-9][0-9,\s]*)\s*<", svg)
    ]
    if not numbers:
        sys.exit("Could not find a view count in the komarev badge:\n" + svg[:500])
    return max(numbers)


def daily_views(history: list[dict]) -> tuple[dict[str, int], set[str]]:
    """Use the first sample on each KST date as a boundary.

    Each interval is labelled with its starting date, not an exact midnight
    count. Extra same-day reads belong to the open interval. When just one
    boundary is missing, show both days as estimates and preserve the sum.
    Resets and longer outages leave a gap, never an invented zero.
    """
    days, estimated = {}, set()
    if not history:
        return days, estimated
    start = previous = sample_time(history[0])
    count = 0
    reset = False
    for prev, cur in zip(history, history[1:]):
        at = sample_time(cur)
        if at < previous:
            raise ValueError("Counter history must be chronological")
        previous = at
        increase = cur["total"] - prev["total"]
        if increase < 0:
            reset = True
        # The collector may add a hit. Equal totals still give a valid zero.
        count += max(0, increase - 1)
        span = (at.date() - start.date()).days
        if not span:
            continue
        if not reset and span == 1:
            days[start.date().isoformat()] = count
        elif not reset and span == 2:
            for offset, share in enumerate((count // 2, count - count // 2)):
                key = (start.date() + timedelta(days=offset)).isoformat()
                days[key] = share
                estimated.add(key)
        start, count, reset = at, 0, False
    return days, estimated


def sample_time(record: dict) -> datetime:
    at = datetime.fromisoformat(record["at"])
    if at.tzinfo is None:
        raise ValueError("Sample timestamp requires a timezone")
    return at.astimezone(KST)


def render(history: list[dict], today: datetime, mobile: bool = False) -> str:
    days, estimated = daily_views(history)
    end = today.astimezone(KST).date() - timedelta(days=1)
    first = end - timedelta(days=DAYS - 1)
    if history:
        first = max(first, min(end, sample_time(history[0]).date()))
    rows = [first + timedelta(days=i) for i in range((end - first).days + 1)]
    values = [days.get(d.isoformat()) for d in rows]
    width, height = (360, 200) if mobile else (840, 212)
    maximum = max([1] + [v for v in values if v is not None])

    left = max(27, 9 * len(str(maximum)) + 8)
    right, top, bottom = width - 22, 77, height - 30
    radius = min(3.1, .35 * (right - left) / max(1, len(rows) - 1))

    def x(i):
        return left + i * (right - left) / max(1, len(rows) - 1)

    def y(v):
        return bottom - v / maximum * (bottom - top)

    path, marks, labels = [], [], []
    connected = False
    for i, (day, value) in enumerate(zip(rows, values)):
        key = day.isoformat()
        if value is None:
            connected = False
            marks.append(f'<path class="missing" d="M{x(i)-2.5:.2f} {bottom}h5"><title>{key} · No data</title></path>')
            continue
        path.append(f"{'L' if connected else 'M'}{x(i):.2f},{y(value):.2f}")
        connected = True
        kind = "estimate" if key in estimated else "dot"
        note = " · Split estimate" if key in estimated else ""
        marks.append(
            f'<circle cx="{x(i):.2f}" cy="{y(value):.2f}" r="{radius:.2f}" class="{kind}">'
            f'<title>{key} · {value}{note}</title></circle>'
        )
    ticks = min(4 if mobile else 7, len(rows))
    for j in range(ticks):
        i = round(j * (len(rows) - 1) / max(1, ticks - 1))
        labels.append(f'<text x="{x(i):.2f}" y="{bottom+21}" text-anchor="middle">{rows[i]:%m/%d}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">Daily profile views · KST</title>
<desc id="desc">Changes between first daily counter samples, labelled by the starting date in Korea. Hollow dots split a two-day total. Missing data breaks the line.</desc>
<style>
text{{font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif;font-size:{13 if mobile else 14}px;fill:#596777}}
.heading{{font-size:16px;font-weight:600;fill:#596777}}
.grid{{stroke:#d8dee4;stroke-width:1}}
.line{{fill:none;stroke:#307b96;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round}}
.dot{{fill:#307b96;stroke:#fff;stroke-width:1}}
.estimate{{fill:#fff;stroke:#307b96;stroke-width:1.8}}
.missing{{stroke:#89939e;stroke-width:2;stroke-linecap:round}}
@media(prefers-color-scheme:dark){{text{{fill:#a7b4c2}}.heading{{fill:#d1d9e0}}.grid{{stroke:#30363d}}.line{{stroke:#81c8dc}}.dot{{fill:#81c8dc;stroke:#0d1117}}.estimate{{fill:#0d1117;stroke:#81c8dc}}}}
</style>
<text x="2" y="23" class="heading">Daily profile views</text>
<text x="{width-3}" y="23" text-anchor="end">{first:%m/%d} – {end:%m/%d} · KST</text>
<circle cx="7" cy="47" r="3.5" class="estimate"/><text x="18" y="52">Split estimate</text>
<path d="M{161 if mobile else 187} 47h6" class="missing"/><text x="{175 if mobile else 201}" y="52">No data</text>
<path d="M{left} {top}H{right}" class="grid" stroke-dasharray="2 4"/>
<path d="M{left} {bottom}H{right}" class="grid"/>
<text x="{left-6}" y="{top+4}" text-anchor="end">{maximum}</text><text x="{left-6}" y="{bottom+4}" text-anchor="end">0</text>
<path d="{' '.join(path)}" class="line"/>{''.join(marks)}{''.join(labels)}
</svg>
"""


def main() -> None:
    history = json.loads(HISTORY.read_text()) if HISTORY.exists() else []
    now = datetime.now(timezone.utc)
    collect = "--render-only" not in sys.argv
    if collect and history and sample_time(history[-1]).date() == now.astimezone(KST).date():
        collect = False
    if collect:
        total = fetch_total()
        now = datetime.now(timezone.utc)
        history.append({"at": now.isoformat(timespec="seconds"), "total": total})
    graph = render(history, now)
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    if collect:
        HISTORY.write_text(json.dumps(history, indent=1) + "\n")
    GRAPH.write_text(graph)
    GRAPH.with_name("daily-mobile.svg").write_text(render(history, now, mobile=True))
    print(f"collected={collect} entries={len(history)} latest_total={history[-1]['total'] if history else None}")


if __name__ == "__main__":
    main()
