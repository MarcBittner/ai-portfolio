"""Ridge regression on log views, judged only on clips newer than the ones it learned from."""

from __future__ import annotations

import math
from statistics import median

from .data import CATEGORIES

NAMES = ["base", "followers", "early shares", "vertical video", "length over 45 s", *CATEGORIES]
TEST_SHARE = 0.25


def features(c: dict) -> list[float]:
    cat = str(c["category"])
    return [
        1.0,
        math.log(max(c["followers"], 1)),
        math.log1p(max(c["early_shares"], 0)),
        float(c["vertical"]),
        max(0.0, math.log(max(c["seconds"], 1) / 45)),
        *[float(cat == k) for k in CATEGORIES],
    ]


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    m = [row + [v] for row, v in zip(a, b, strict=True)]
    n = len(m)
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [x - f * y for x, y in zip(m[r], m[i], strict=True)]
    return [m[i][n] / m[i][i] for i in range(n)]


def quantile(values: list[float], q: float) -> float:
    s = sorted(values)
    pos = q * (len(s) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def fit(rows: list[dict], ridge: float = 1.0) -> dict:
    x = [features(r) for r in rows]
    y = [math.log(r["views"]) for r in rows]
    k = len(NAMES)
    a = [[sum(row[i] * row[j] for row in x) + (ridge if i == j and i else 0.0) for j in range(k)] for i in range(k)]
    w = solve(a, [sum(row[i] * t for row, t in zip(x, y, strict=True)) for i in range(k)])
    resid = [t - sum(p * q for p, q in zip(w, row, strict=True)) for row, t in zip(x, y, strict=True)]
    return {
        "w": w,
        "low": quantile(resid, 0.1),
        "mid": quantile(resid, 0.5),
        "high": quantile(resid, 0.9),
        "typical": [median(col) if i in (1, 2, 4) else sum(col) / len(col) for i, col in enumerate(zip(*x, strict=True))],
    }


def predict(m: dict, clip: dict) -> dict:
    x = features(clip)
    z = sum(p * q for p, q in zip(m["w"], x, strict=True))
    parts = [(n, m["w"][i] * (x[i] - m["typical"][i])) for i, n in enumerate(NAMES) if i]
    cat = sum(v for n, v in parts if n in CATEGORIES)
    reasons = [(n, v) for n, v in parts if n not in CATEGORIES] + [(f"category: {clip['category']}", cat)]
    return {
        "views": round(math.exp(z + m["mid"])),
        "low": round(math.exp(z + m["low"])),
        "high": round(math.exp(z + m["high"])),
        "reasons": [{"name": n, "times": round(math.exp(v), 2)} for n, v in sorted(reasons, key=lambda t: -abs(t[1])) if abs(v) >= 0.05],
    }


def evaluate(train: list[dict], test: list[dict]) -> dict:
    """Train may be raw; test is always the checked rows, so two models are marked on the same exam."""
    m = fit(train)
    by_cat: dict[str, list[int]] = {}
    for r in train:
        by_cat.setdefault(r["category"], []).append(r["views"])
    usual = {k: median(v) for k, v in by_cat.items()}
    preds = [predict(m, r) for r in test]

    def error(guesses: list[float]) -> float:
        return round(100 * median(abs(g - r["views"]) / r["views"] for g, r in zip(guesses, test, strict=True)), 1)

    top = max(1, len(test) // 10)
    best = sorted(range(len(test)), key=lambda i: -preds[i]["views"])[:top]
    bar = quantile([r["views"] for r in test], 0.75)
    return {
        "trained_on": len(train),
        "tested_on": len(test),
        "error_pct": error([p["views"] for p in preds]),
        "baseline_error_pct": error([usual[r["category"]] for r in test]),
        "inside_range_pct": round(100 * sum(p["low"] <= r["views"] <= p["high"] for p, r in zip(preds, test, strict=True)) / len(test), 1),
        "top_picks_hit_pct": round(100 * sum(test[i]["views"] >= bar for i in best) / top),
    }
