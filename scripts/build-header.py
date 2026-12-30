#!/usr/bin/env python3
"""Draw the README header: many models that agree on the data and differ elsewhere.

The curves are samples from a Gaussian process fitted to the marked points, so
every one passes through all of them. Run by hand only when the look changes;
the daily job does not call it.
    pip install numpy
    python scripts/build-header.py
"""
from pathlib import Path

import numpy as np

WIDTH, HEIGHT, MARGIN = 840, 190, 6
CURVES, SEED, LENGTH = 46, 11, .062
X = np.array([.07, .2, .27, .46, .55, .78, .9])
Y = np.array([-.35, .45, .6, -.55, -.25, .55, .1])
THEMES = {
    "light": dict(curve="#24584a", point="#17231d"),
    "dark": dict(curve="#7fb4a0", point="#f0f6fc"),
}


def kernel(a, b):
    return .62 * np.exp(-(a[:, None] - b[None])**2 / (2 * LENGTH**2))


def sample(grid):
    weights = kernel(grid, X) @ np.linalg.inv(kernel(X, X) + 1e-5 * np.eye(len(X)))
    values, vectors = np.linalg.eigh(kernel(grid, grid) - weights @ kernel(X, grid))
    noise = np.random.default_rng(SEED).standard_normal((len(grid), CURVES))
    return ((weights @ Y)[:, None] + vectors * np.sqrt(np.clip(values, 0, None)) @ noise).T


def main():
    grid = np.linspace(0, 1, 169)
    curves = sample(grid)
    low, high = curves.min(), curves.max()
    y = lambda v: MARGIN + (high - v) / (high - low) * (HEIGHT - 2 * MARGIN)
    lines = "\n".join(
        '<path d="M' + " ".join(f"{a*WIDTH:.0f},{y(b):.1f}" for a, b in zip(grid, c)) + '"/>'
        for c in curves)
    points = "".join(f'<circle cx="{a*WIDTH:.1f}" cy="{y(b):.1f}" r="4.5"/>' for a, b in zip(X, Y))
    out = Path(__file__).resolve().parent.parent / "assets"
    for theme, c in THEMES.items():
        (out / f"models-{theme}.svg").write_text(f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img">
<title>{CURVES} different models that fit the same {len(X)} data points</title>
<g fill="none" stroke="{c['curve']}" stroke-opacity=".36" stroke-linejoin="round">
{lines}
</g>
<g fill="{c['point']}">{points}</g>
</svg>
""", encoding="utf-8")


if __name__ == "__main__":
    main()
