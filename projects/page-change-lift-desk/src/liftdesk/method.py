"""Matched difference-in-differences on log clicks, with a check on the weeks before and a range from unchanged pages."""
from __future__ import annotations

import heapq
import math
import random
from statistics import mean, median, stdev

PRE = 16
HOLDOUT = 8
POST_MAX = 12
MIN_POST = 4
SETTLED_POST = 8
MIN_PAGES = 8
MIN_CONTROLS = 20
MIN_CLICKS = 5
NEIGHBOURS = 5
Z90 = 1.645
DRIFT_LIMIT = 0.04
DRAWS = 300


def _logs(values: list, start: int, end: int) -> list[float]:
    return [math.log1p(v) for v in values[start:end]]


def _complete(values: list, start: int, end: int) -> bool:
    return len(values) >= end and all(v is not None for v in values[start:end])


def _matcher(logs: dict, pool: list[str], week: int):
    """Matching never sees the last HOLDOUT weeks before the change, so they can test the match."""
    lo, hi = week - PRE, week - HOLDOUT
    shapes = {}
    for page, values in logs.items():
        fit = values[lo:hi]
        level = sum(fit) / len(fit)
        shapes[page] = level, [v - level for v in fit]
    scale = math.sqrt(hi - lo)

    def nearest(page: str) -> list[str]:
        level, shape = shapes[page]

        def distance(other: str) -> float:
            return math.dist(shape, shapes[other][1]) / scale + 0.1 * abs(level - shapes[other][0])

        return heapq.nsmallest(NEIGHBOURS, (p for p in pool if p != page), key=distance)

    return nearest


def _shift(values: list[float], before: tuple[int, int], after: tuple[int, int]) -> float:
    return sum(values[after[0] : after[1]]) / (after[1] - after[0]) - sum(values[before[0] : before[1]]) / (before[1] - before[0])


def _effects(logs: dict, pages: list[str], matches: dict, before, after) -> list[float]:
    shifts = {p: _shift(logs[p], before, after) for p in {*pages, *(c for p in pages for c in matches[p])}}
    return [shifts[p] - sum(shifts[c] for c in matches[p]) / len(matches[p]) for p in pages]


def _pct(x: float) -> float:
    return round(100 * math.expm1(x), 1)


def _refuse(reason: str, **extra) -> dict:
    return {"status": "no_number", "reason": reason, **extra}


def measure(series: dict[str, list], changed: list[str], week: int, pool: list[str]) -> dict:
    weeks = max(len(v) for v in series.values())
    post = min(weeks - week, POST_MAX)
    if week < PRE:
        return _refuse(f"Only {max(week, 0)} weeks of data before the change; at least {PRE} are needed.")
    if post < MIN_POST:
        return _refuse(f"Only {max(post, 0)} weeks since the change; wait until there are at least {MIN_POST}.")
    lo, hi = week - PRE, week + post
    used = [p for p in changed if _complete(series[p], lo, hi) and median(series[p][lo:week]) >= MIN_CLICKS]
    controls = [p for p in pool if _complete(series[p], lo, hi) and median(series[p][lo:week]) >= MIN_CLICKS]
    dropped = len(changed) - len(used)
    if len(used) < MIN_PAGES:
        return _refuse(f"Only {len(used)} changed pages have complete data and enough traffic; {MIN_PAGES} are needed.", dropped=dropped)
    if len(controls) < MIN_CONTROLS:
        return _refuse(f"Only {len(controls)} usable unchanged pages; {MIN_CONTROLS} are needed.", dropped=dropped)

    logs = {p: [math.log1p(v or 0) for v in series[p][:hi]] for p in [*used, *controls]}
    nearest = _matcher(logs, controls, week)
    matches = {p: nearest(p) for p in used}
    control_matches = {c: nearest(c) for c in controls}
    rng = random.Random(week)

    def null_spread(before, after) -> float:
        """How far an average of this many untouched pages strays from zero by chance."""
        null = _effects(logs, controls, control_matches, before, after)
        return stdev(mean(rng.choices(null, k=len(used))) for _ in range(DRAWS))

    held = (week - PRE, week - HOLDOUT), (week - HOLDOUT, week)
    drifts = _effects(logs, used, matches, *held)
    drift = mean(drifts)
    drift_se = max(stdev(drifts) / math.sqrt(len(used)), null_spread(*held))
    if abs(drift) > DRIFT_LIMIT and abs(drift) > 2.5 * drift_se:
        return _refuse(
            f"The changed pages were already moving {_pct(drift):+.1f}% against their matches before the change, "
            "so the difference afterwards cannot be put down to it.",
            dropped=dropped, drift_pct=_pct(drift),
        )

    before, after = (week - PRE, week), (week, week + post)
    effects = _effects(logs, used, matches, before, after)
    effect = mean(effects)
    se = max(stdev(effects) / math.sqrt(len(used)), null_spread(before, after))
    low, high = effect - Z90 * se, effect + Z90 * se
    naive = mean(_shift(logs[p], before, after) for p in used)

    def index(groups: list[list[str]]) -> list[float]:
        line = [mean(mean(logs[p][w] for p in g) for g in groups) for w in range(lo, hi)]
        base = mean(line[:PRE])
        return [round(100 * math.exp(v - base), 1) for v in line]

    return {
        "status": "ok",
        "provisional": post < SETTLED_POST,
        "verdict": "gain" if low > 0 else "loss" if high < 0 else "no clear effect",
        "effect_pct": _pct(effect),
        "low_pct": _pct(low),
        "high_pct": _pct(high),
        "naive_pct": _pct(naive),
        "drift_pct": _pct(drift),
        "pages": len(used),
        "controls": len({c for m in matches.values() for c in m}),
        "dropped": dropped,
        "post_weeks": post,
        "log_effect": effect,
        "log_se": se,
        "chart": {"changed": index([used]), "matched": index([matches[p] for p in used]), "change_at": PRE},
    }
