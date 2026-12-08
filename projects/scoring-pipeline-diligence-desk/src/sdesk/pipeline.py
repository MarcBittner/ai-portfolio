"""Two versions of the same momentum score: the fragile one a review inherits, and the hardened rerun."""
from __future__ import annotations

import math
from collections import defaultdict

W_VIEWS, W_FOLLOWERS, W_ENGAGE = 0.5, 0.3, 0.2


def group(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        out[r["creator"]].append(r)
    return out


def raw_fragile(rows: list[dict]) -> float:
    """Windows by list position, no validation: a zero, a None or a reordered row breaks or skews it."""
    recent, prev = rows[-7:], rows[-14:-7]
    view_growth = sum(r["views"] for r in recent) / sum(r["views"] for r in prev) - 1
    follower_growth = rows[-1]["followers"] / rows[0]["followers"] - 1
    engage = sum(r["engagements"] for r in recent) / sum(r["views"] for r in recent)
    return W_VIEWS * view_growth + W_FOLLOWERS * follower_growth + W_ENGAGE * engage * 10


def minmax(raw: dict[str, float]) -> dict[str, float]:
    lo, hi = min(raw.values()), max(raw.values())
    span = (hi - lo) or 1.0
    return {k: round(100 * (v - lo) / span, 2) for k, v in raw.items()}


def run_fragile(rows: list[dict]) -> dict:
    """Batch semantics of the inherited job: the first exception kills the whole run."""
    raw: dict[str, float] = {}
    try:
        for cid, rs in group(rows).items():
            raw[cid] = raw_fragile(rs)
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "scores": {}}
    return {"ok": True, "error": None, "scores": minmax(raw)}


def harden(rows: list[dict]) -> tuple[dict[str, list[dict]], dict[str, int]]:
    """Validate, dedupe, sort and unit-correct. Returns clean series per creator and counters of what was fixed."""
    fixed = {"duplicates_dropped": 0, "invalid_quarantined": 0, "units_corrected": 0, "zero_followers_filled": 0, "outliers_replaced": 0}
    seen: set[tuple[str, int]] = set()
    by: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        key = (r["creator"], r["day"])
        if key in seen:
            fixed["duplicates_dropped"] += 1
            continue
        if not isinstance(r["views"], (int, float)) or r["views"] < 0 or r["followers"] is None or r["followers"] < 0:
            fixed["invalid_quarantined"] += 1
            continue
        seen.add(key)
        by[r["creator"]].append(dict(r))
    for rs in by.values():
        rs.sort(key=lambda r: r["day"])
        ref = sorted(r["views"] for r in rs)[int(0.75 * len(rs))]
        for r in rs:
            if r["source"] == "B" and r["views"] < ref / 300 and r["views"] * 1000 > ref / 3:
                r["views"] *= 1000
                r["engagements"] *= 1000
                fixed["units_corrected"] += 1
        med = sorted(r["views"] for r in rs)[len(rs) // 2]
        for r in rs:
            if r["views"] > 10 * med:
                r["views"] = med
                fixed["outliers_replaced"] += 1
        last_good = next((r["followers"] for r in rs if r["followers"] > 0), 0)
        for r in rs:
            if r["followers"] == 0 and last_good:
                r["followers"] = last_good
                fixed["zero_followers_filled"] += 1
    return by, fixed


def _window(rs: list[dict], last_day: int, start: int, end: int) -> list[dict]:
    return [r for r in rs if last_day - end < r["day"] <= last_day - start]


def run_hardened(rows: list[dict], stale_after: int = 2) -> dict:
    by, fixed = harden(rows)
    horizon = max((r["day"] for rs in by.values() for r in rs), default=0)
    raw: dict[str, float] = {}
    skipped: dict[str, str] = {}
    for cid, rs in by.items():
        last = rs[-1]["day"]
        if horizon - last > stale_after:
            skipped[cid] = f"stale: last data day {last} of {horizon}"
            continue
        recent, prev = _window(rs, last, 0, 7), _window(rs, last, 7, 14)
        pv = math.fsum(r["views"] for r in prev)
        rv = math.fsum(r["views"] for r in recent)
        if len(recent) < 4 or len(prev) < 4 or pv <= 0 or rv <= 0 or rs[0]["followers"] <= 0:
            skipped[cid] = "too little valid data"
            continue
        vg = min(max(rv / pv - 1, -0.9), 1.5)
        fg = min(max(rs[-1]["followers"] / rs[0]["followers"] - 1, -0.5), 1.0)
        er = math.fsum(r["engagements"] for r in recent) / rv
        raw[cid] = W_VIEWS * vg + W_FOLLOWERS * fg + W_ENGAGE * er * 10
    ranked = sorted(raw, key=lambda k: (raw[k], k))
    n = max(len(ranked) - 1, 1)
    scores = {k: round(100 * i / n, 2) for i, k in enumerate(ranked)}
    return {"ok": True, "error": None, "scores": scores, "skipped": skipped, "fixed": fixed}


def spearman(a: dict[str, float], b: dict[str, float]) -> float | None:
    keys = sorted(set(a) & set(b))
    if len(keys) < 3:
        return None

    def ranks(d: dict[str, float]) -> dict[str, float]:
        order = sorted(keys, key=lambda k: (d[k], k))
        return {k: float(i) for i, k in enumerate(order)}

    ra, rb = ranks(a), ranks(b)
    n = len(keys)
    d2 = math.fsum((ra[k] - rb[k]) ** 2 for k in keys)
    return round(1 - 6 * d2 / (n * (n * n - 1)), 3)
