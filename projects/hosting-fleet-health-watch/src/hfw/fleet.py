"""Deterministic one-hour fleet of WordPress hosting servers, one sample a minute."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

MINUTES = 60
ROLES = {"web": 8, "db": 2, "cache": 2}


@dataclass
class Server:
    id: str
    role: str
    series: dict[str, list[float]] = field(default_factory=dict)


def _noise(rng: random.Random, scale: float) -> float:
    return rng.gauss(0, scale)


def _base(role: str, rng: random.Random) -> dict[str, list[float]]:
    s: dict[str, list[float]] = {}
    for m in range(MINUTES):
        wave = math.sin(m / 9)
        row = {
            "cpu_pct": 38 + 4 * wave + _noise(rng, 2),
            "mem_pct": 55 + _noise(rng, 1),
            "disk_pct": 41 + m * 0.01,
            "load1": 1.6 + 0.2 * wave + _noise(rng, 0.1),
            "ttfb_ms": 180 + 10 * wave + _noise(rng, 8),
            "err5xx_pct": max(0.0, 0.2 + _noise(rng, 0.05)),
            "fpm_busy_pct": 35 + 5 * wave + _noise(rng, 2),
            "db_threads": 24 + _noise(rng, 2),
            "redis_evictions": 0.0,
        }
        if role != "web":
            row["ttfb_ms"] = 0.0
            row["err5xx_pct"] = 0.0
            row["fpm_busy_pct"] = 0.0
        if role != "db":
            row["db_threads"] = 0.0
        for k, v in row.items():
            s.setdefault(k, []).append(round(v, 2))
    return s


def build_fleet(seed: int = 7) -> dict[str, Server]:
    rng = random.Random(seed)
    fleet: dict[str, Server] = {}
    for role, n in ROLES.items():
        for i in range(1, n + 1):
            sid = f"{role}-{i:02d}"
            fleet[sid] = Server(sid, role, _base(role, rng))
    _inject(fleet)
    return fleet


def _inject(fleet: dict[str, Server]) -> None:
    w = fleet["web-07"].series
    for m in range(25, MINUTES):
        k = m - 25
        w["fpm_busy_pct"][m] = round(min(100.0, 40 + k * 1.75), 2)
        w["ttfb_ms"][m] = round(180 + k * k * 0.9, 2)
        w["load1"][m] = round(1.7 + k * 0.12, 2)
        w["err5xx_pct"][m] = round(0.2 + (max(0, k - 22) ** 1.5) * 0.35, 2)
        w["cpu_pct"][m] = round(40 + k * 0.9, 2)

    d = fleet["db-02"].series
    for m in range(MINUTES):
        d["disk_pct"][m] = round(71 + m * 0.25, 2)
    for m in range(35, MINUTES):
        d["db_threads"][m] = round(24 + (m - 35) * 1.6, 2)

    c = fleet["cache-01"].series
    for m in range(40, MINUTES):
        c["mem_pct"][m] = round(min(99.0, 70 + (m - 40) * 1.4), 2)
        c["redis_evictions"][m] = round(max(0.0, (m - 48) * 35.0), 2)

    t = fleet["web-03"].series
    t["cpu_pct"][44] = 91.0
    t["load1"][44] = 6.2
