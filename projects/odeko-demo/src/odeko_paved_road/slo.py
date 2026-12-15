"""Error budget and burn rate. budget = 1 - objective; burn = observed error ratio / budget."""

from __future__ import annotations

WINDOW_DAYS = 30


def budget(objective_pct: float) -> float:
    return round(1 - objective_pct / 100, 9)


def error_ratio(series: list[tuple[float, float]]) -> float:
    """series: (requests, errors) per interval."""
    total = sum(r for r, _ in series)
    return sum(e for _, e in series) / total if total else 0.0


def burn_rate(series: list[tuple[float, float]], objective_pct: float) -> float:
    return error_ratio(series) / budget(objective_pct)


def budget_minutes(objective_pct: float) -> float:
    return round(budget(objective_pct) * WINDOW_DAYS * 24 * 60, 1)
