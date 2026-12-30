"""Record the Komarev counter and plot daily changes using KST sample dates."""
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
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
    shown = [d for d in days if first.isoformat() <= d <= end.isoformat()]
    if shown:  # The newest day is only complete after the next sample.
        end = date.fromisoformat(max(shown))
    rows = [first + timedelta(days=i) for i in range((end - first).days + 1)]
    total = sum(days[d] for d in shown)
    peak = max(shown, key=lambda d: days[d], default=None)
    maximum = max(1, days[peak]) if peak else 1

    width, height = (360, 190) if mobile else (840, 200)
    top, bottom = 74, height - 30
    step = width / len(rows)
    bar = min(14, step - (1 if step < 5 else 2))
    estimates = any(d in estimated for d in shown)

    def left(i):
        return step * i + (step - bar) / 2

    marks, labels = [], []
    for i, day in enumerate(rows):
        key = day.isoformat()
        if key not in days:
            marks.append(f'<g class="missing"><title>{key}: no data</title></g>')
            continue
        value = days[key]
        kind = "estimate" if key in estimated else "day"
        note = " (half of a two-day count)" if key in estimated else ""
        h = value / maximum * (bottom - top)
        r = min(2.5, bar / 2, h)
        marks.append(
            f'<path class="{kind}" d="M{left(i):.2f} {bottom}v{r-h:.2f}q0 {-r:.2f} {r:.2f} {-r:.2f}'
            f'h{bar-2*r:.2f}q{r:.2f} 0 {r:.2f} {r:.2f}v{h-r:.2f}z"><title>{key}: {value}{note}</title></path>'
        )
        if key == peak and value:
            x = min(max(left(i) + bar / 2, 10), width - 10)
            labels.append(f'<text x="{x:.2f}" y="{top-7}" text-anchor="middle">{value}</text>')
    # Name each month under its first shown day; skip a stub too short for its name.
    starts = [i for i, day in enumerate(rows) if i == 0 or day.day == 1]
    for i, following in zip(starts, [*starts[1:], len(rows)]):
        if (following - i) * step > 34:
            labels.append(f'<text x="{step*i:.2f}" y="{bottom+21}">{rows[i]:%b}</text>')
    caption = f"views in {len(rows)} days"
    note = "Paler bars split a two-day count" if estimates else ""
    note_at = f'x="0" y="{height+14}"' if mobile else f'x="{width}" y="32" text-anchor="end"'
    if mobile and note:
        height += 20
    note = f'<text {note_at}>{note}</text>' if note else ""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height+14}" viewBox="0 -14 {width} {height+14}" role="img" aria-labelledby="title desc">
<title id="title">{total} {caption}</title>
<desc id="desc">Daily profile views from {first} to {end} in Korean time, peaking at {maximum}. Paler bars split a two-day count evenly. Days without data are left empty.</desc>
<style>
text{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-size:{13 if mobile else 14}px;fill:#59636e}}
.total{{font-size:32px;font-weight:600;fill:#1f2328}}
.caption{{font-size:16px}}
.day,.estimate{{fill:#3a7763}}
.estimate{{fill-opacity:.45}}
.base{{stroke:#d1d9e0}}
@media(prefers-color-scheme:dark){{text{{fill:#9198a1}}.total{{fill:#f0f6fc}}.day,.estimate{{fill:#7fb4a0}}.base{{stroke:#3d444d}}}}
</style>
<text x="0" y="32"><tspan class="total">{total}</tspan><tspan class="caption" dx="8">{caption}</tspan></text>
{"".join(marks)}
<path class="base" d="M0 {bottom+.5}H{width}"/>
{"".join(labels)}{note}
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
