from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from playbook.data import AS_OF, EVENTS, LOCATIONS, actual_covers, event_factor, history


def _clean(loc: str, series: list[tuple[date, int]]) -> list[tuple[date, float]]:
    return [(d, c / event_factor(loc, d, "listed")) for d, c in series]


def predict(loc: str, target: date, upto: date = AS_OF) -> dict:
    series = [(d, c) for d, c in history(loc) if d <= upto]
    clean = _clean(loc, series)
    same = [c for d, c in clean if d.weekday() == target.weekday()][-4:]
    base = mean(same)
    last7 = sum(c for _, c in clean[-7:])
    prev7 = sum(c for _, c in clean[-14:-7])
    trend = min(1.08, max(0.92, last7 / prev7 if prev7 else 1.0))
    evs = [e for e in EVENTS if e["loc"] == loc and e["date"] == target]
    mult = event_factor(loc, target, "listed")
    return {"covers": round(base * trend * mult), "base": round(base), "trend": round(trend, 3),
            "events": [{"name": e["name"], "uplift": e["listed"]} for e in evs],
            "weeks_used": len(same)}


def naive(loc: str, target: date, upto: date = AS_OF) -> int:
    d = target - timedelta(days=7)
    while d > upto:
        d -= timedelta(days=7)
    return dict(history(loc))[d]


def backtest(days: int = 14) -> dict:
    rows, err_f, err_n = [], [], []
    for loc in LOCATIONS:
        for k in range(days, 0, -1):
            d = AS_OF - timedelta(days=k - 1)
            actual = actual_covers(loc, d)
            f = predict(loc, d, upto=d - timedelta(days=1))["covers"]
            n = naive(loc, d, upto=d - timedelta(days=1))
            err_f.append(abs(f - actual) / actual)
            err_n.append(abs(n - actual) / actual)
    rows = {"days": days, "points": len(err_f), "model_mape": round(100 * mean(err_f), 1),
            "naive_mape": round(100 * mean(err_n), 1)}
    return rows
