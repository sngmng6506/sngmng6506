#!/usr/bin/env python3
"""Draw the README header: many models that agree on the data and differ elsewhere.

The curves are samples from a Gaussian process fitted to the marked points, so
every one passes through all of them. Each curve wanders as a mix of slow and fast random swings on a loop
length of its own, so the picture as a whole does not visibly repeat. Run by hand only when the look changes;
the daily job does not call it.
    pip install numpy
    python scripts/build-header.py
"""
from pathlib import Path

import numpy as np

WIDTH, HEIGHT, MARGIN = 840, 190, 6
CURVES, SEED, LENGTH = 30, 11, .062
FRAMES, SECONDS = 20, (20, 44)  # keyframes per loop, range of loop lengths
SPREAD = .5   # how far curves stray between the points; 1 is the plain Gaussian process
LIMIT = 1.45
UNIT = 4  # drawing units per px; whole numbers in relative steps keep the file small
SWINGS = {1: .62, 2: .62, 3: .48}  # swings per loop: weight (squares sum to 1)
X = np.array([.07, .2, .27, .46, .55, .78, .9])
Y = np.array([-.35, .45, .6, -.55, -.25, .55, .1])
THEMES = {
    "light": dict(curve="#24584a", point="#17231d"),
    "dark": dict(curve="#7fb4a0", point="#f0f6fc"),
}


def kernel(a, b):
    return .62 * np.exp(-(a[:, None] - b[None])**2 / (2 * LENGTH**2))


def knots():
    """x positions of the curve knots; every data point is one of them."""
    edges = np.concatenate([[0], X, [1]])
    parts = [np.linspace(a, b, max(2, round((b - a) / .045)), endpoint=False)
             for a, b in zip(edges, edges[1:])]
    return np.append(np.concatenate(parts), 1)


def sample(grid):
    """Curves by frame, shape (FRAMES, CURVES, len(grid)), and each curve's loop length."""
    weights = kernel(grid, X) @ np.linalg.inv(kernel(X, X) + 1e-6 * np.eye(len(X)))
    values, vectors = np.linalg.eigh(kernel(grid, grid) - weights @ kernel(X, grid))
    root = vectors * np.sqrt(np.clip(values, 0, None))
    rng = np.random.default_rng(SEED)
    turn = 2 * np.pi * np.arange(FRAMES)[:, None, None] / FRAMES
    noise = 0
    for k, weight in SWINGS.items():
        a, b = rng.standard_normal((2, CURVES, len(grid)))
        noise = noise + weight * (np.cos(k * turn) * a + np.sin(k * turn) * b)
    return weights @ Y + SPREAD * noise @ root.T, rng.uniform(*SECONDS, CURVES)


def main():
    grid = knots()
    curves, seconds = sample(grid)
    # Bend rare extremes back so they do not flatten the rest of the picture.
    soft = lambda v: LIMIT * np.tanh(v / LIMIT)
    curves, data = soft(curves), soft(Y)
    low, high = curves.min(), curves.max()
    scale = (HEIGHT - 2 * MARGIN) / (high - low)
    y = lambda v: MARGIN + (high - v) * scale

    def path(values):
        """Smooth cubic through the knots, written as relative whole-number steps."""
        q = lambda v: int(round(v * UNIT))
        join = lambda *v: "".join(f"{n}" if n < 0 or i == 0 else f" {n}" for i, n in enumerate(v))
        slope, px, py = -np.gradient(values, grid) * scale, grid * WIDTH, y(values)
        step = np.diff(grid) / 3
        ax, ay = 0, q(py[0])
        out = [f"M0 {ay}c", join(q(step[0]*WIDTH), q(py[0] + slope[0]*step[0]) - ay)]
        for i in range(1, len(grid)):
            h, bx, by = step[i-1], q(px[i]), q(py[i])
            pair = join(q(px[i] - h*WIDTH) - ax, q(py[i] - slope[i]*h) - ay, bx - ax, by - ay)
            out.append(("s" if i > 1 else " ") + pair)
            ax, ay = bx, by
        return "".join(out)

    still, moving = [], []
    for i in range(CURVES):
        frames = [path(f[i]) for f in curves]
        still.append(f'<path d="{frames[0]}"/>')
        moving.append(f'<path d="{frames[0]}"><animate attributeName="d" dur="{seconds[i]:.1f}s" '
                      f'repeatCount="indefinite" values="{";".join([*frames, frames[0]])}"/></path>')
    points = "".join(f'<circle cx="{a*WIDTH:.1f}" cy="{y(b):.1f}" r="4.5"/>' for a, b in zip(X, data))
    newline = "\n"
    out = Path(__file__).resolve().parent.parent / "assets"
    for theme, c in THEMES.items():
        (out / f"models-{theme}.svg").write_text(f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img">
<title>{CURVES} different models that fit the same {len(X)} data points</title>
<style>.still{{display:none}}@media(prefers-reduced-motion:reduce){{.still{{display:inline}}.moving{{display:none}}}}</style>
<g fill="none" stroke="{c['curve']}" stroke-opacity=".42" stroke-width="{UNIT}" transform="scale({1/UNIT:g})">
<g class="still">{"".join(still)}</g>
<g class="moving">
{newline.join(moving)}
</g>
</g>
<g fill="{c['point']}">{points}</g>
</svg>
""", encoding="utf-8")


if __name__ == "__main__":
    main()
