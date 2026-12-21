"""Health checks plus early-degradation detection over the fleet series."""
from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass

from .fleet import Server

CHECKS = {
    "fpm_busy_pct": ("PHP-FPM pool busy", 85.0),
    "err5xx_pct": ("5xx rate", 1.0),
    "ttfb_ms": ("time to first byte", 600.0),
    "mem_pct": ("memory used", 90.0),
    "disk_pct": ("disk used", 90.0),
    "redis_evictions": ("Redis evictions per min", 100.0),
}
SUSTAIN = 3
EARLY_Z = 4.0
BASE_WINDOW = 20


@dataclass
class Alert:
    id: str
    server: str
    metric: str
    kind: str
    severity: str
    summary: str
    since_min: int
    value: float

    def dict(self) -> dict:
        return asdict(self)


def _sustained(series: list[float], limit: float, n: int = SUSTAIN) -> int | None:
    run = 0
    for i, v in enumerate(series):
        run = run + 1 if v >= limit else 0
        if run >= n:
            return i - n + 1
    return None


def _drift(series: list[float]) -> int | None:
    base = series[:BASE_WINDOW]
    mu, sd = statistics.fmean(base), max(statistics.pstdev(base), 1e-6)
    run = 0
    for i in range(BASE_WINDOW, len(series)):
        run = run + 1 if (series[i] - mu) / sd >= EARLY_Z else 0
        if run >= SUSTAIN + 2:
            return i - run + 1
    return None


def hours_to_full(disk: list[float]) -> float | None:
    tail = disk[-20:]
    n = len(tail)
    xs = range(n)
    mx, my = (n - 1) / 2, statistics.fmean(tail)
    den = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, tail, strict=True)) / den
    if slope <= 0:
        return None
    return round((100 - tail[-1]) / slope / 60, 1)


def evaluate(fleet: dict[str, Server], upto: int) -> list[Alert]:
    alerts: list[Alert] = []
    for s in fleet.values():
        for metric, (label, limit) in CHECKS.items():
            series = s.series[metric][: upto + 1]
            if not any(series):
                continue
            hit = _sustained(series, limit)
            if hit is not None:
                alerts.append(Alert(f"{s.id}:{metric}:breach", s.id, metric, "breach", "critical",
                                    f"{label} at {series[-1]:g} (limit {limit:g}) for {upto - hit + 1} min", hit, series[-1]))
                continue
            if metric in ("disk_pct", "redis_evictions"):
                continue
            drift = _drift(series)
            if drift is not None:
                alerts.append(Alert(f"{s.id}:{metric}:drift", s.id, metric, "degradation", "warning",
                                    f"{label} drifting away from its own baseline since minute {drift}, now {series[-1]:g}", drift, series[-1]))
        disk = s.series["disk_pct"][: upto + 1]
        eta = hours_to_full(disk) if len(disk) >= 20 else None
        if eta is not None and eta < 24 and disk[-1] < CHECKS["disk_pct"][1]:
            alerts.append(Alert(f"{s.id}:disk_pct:forecast", s.id, "disk_pct", "forecast", "warning",
                                f"disk {disk[-1]:g}% used, full in about {eta:g} h at the current rate", max(0, upto - 19), disk[-1]))
    order = {"critical": 0, "warning": 1}
    return sorted(alerts, key=lambda a: (order[a.severity], a.server))
