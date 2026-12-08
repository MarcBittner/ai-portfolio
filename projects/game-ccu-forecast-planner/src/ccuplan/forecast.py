"""Seasonal forecast: median of the same weekday and time in history, scaled by the recent trend, then events on top."""
import statistics

from ccuplan import data


def baseline(day: int, weeks: int = data.HISTORY_WEEKS, use_history: list | None = None) -> list[float]:
    hist = use_history or data.history()
    hist = [h for h in hist if h[0] < weeks]
    by_week = {w: sum(sum(c) for ww, _, c in hist if ww == w) for w in range(weeks)}
    growth = (by_week[weeks - 1] / by_week[0]) ** (1 / (weeks - 1)) if weeks > 1 else 1.0
    curves = [[v * growth ** (weeks - w) for v in c] for w, d, c in hist if d == day]
    return [statistics.median(col) for col in zip(*curves, strict=True)]


def with_events(base: list[float], events: list[dict]) -> list[float]:
    out = list(base)
    for e in events:
        out = [v * data.event_factor(i * data.STEP_MIN, e["start_min"], e["duration_min"], e["multiplier"])
               for i, v in enumerate(out)]
    return out


def mape(pred: list[float], actual: list[float]) -> float:
    return 100 * sum(abs(p - a) / a for p, a in zip(pred, actual, strict=True)) / len(actual)


def backtest() -> dict:
    """Forecast week 2 from weeks 0-1 only, every weekday."""
    hist = data.history()
    rows = {data.DAYS[d]: round(mape(baseline(d, 2, hist), hist[14 + d][2]), 1) for d in range(7)}
    return {"mape_by_day": rows, "worst": max(rows.values())}
