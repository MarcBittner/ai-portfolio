"""Synthetic periodic-auction venue: a seeded cycle log and the live board state."""

from __future__ import annotations

import random

SEED = 20261215
CYCLE_PERIOD_S = 5
SEED_CYCLES = 500
MISSED_CYCLES = (141, 287, 433)
START_CYCLES = 420
OPEN_S = 9 * 3600 + 30 * 60
ONPREM = "onprem-nj-1"
STANDBY = "aws-us-west-2-standby"
RPO_LIMIT_S = 5


def _clock(i: int) -> str:
    s = OPEN_S + i * CYCLE_PERIOD_S
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def make_cycle(i: int) -> dict:
    r = random.Random(SEED * 10007 + i)
    orders = r.randint(180, 420)
    matched = int(orders * r.uniform(0.84, 0.95))
    cycle = {
        "n": i + 1,
        "at": _clock(i),
        "orders": orders,
        "matched": matched,
        "unmatched": orders - matched,
        "notional_musd": round(matched * r.uniform(0.04, 0.11), 1),
        "duration_ms": r.randint(180, 950),
        "cutoff_margin_ms": r.randint(40, 400),
        "missed": False,
        "node": ONPREM,
    }
    if i in MISSED_CYCLES:
        return _missed(cycle, r.randint(8, 60))
    return cycle


def _missed(cycle: dict, over_ms: int) -> dict:
    return {**cycle, "matched": 0, "unmatched": cycle["orders"], "notional_musd": 0.0,
            "cutoff_margin_ms": -over_ms, "missed": True}


def seed_log() -> list[dict]:
    return [make_cycle(i) for i in range(SEED_CYCLES)]


class Board:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.cycles = [make_cycle(i) for i in range(START_CYCLES)]
        self.node = ONPREM
        self.incident: dict | None = None
        self.paused = False
        self.release_ok = True
        self.promoted = False
        self.held_ticks = 0

    def apply_incident(self, scenario: dict | None) -> None:
        self.incident = scenario
        self.release_ok = not (scenario and scenario["id"] == "bad-release")

    def _outage(self) -> bool:
        if not self.incident or self.node != ONPREM:
            return False
        probes = self.incident["signals"]["probes"]
        return all(v == "fail" for k, v in probes.items() if k.startswith("external"))

    @property
    def lag_s(self) -> float:
        if self.node != ONPREM:
            return 0.0
        if self.incident:
            return float(self.incident["signals"]["db_replica_lag_s"])
        return round(1.5 + (len(self.cycles) % 7) / 10, 1)

    def tick(self) -> dict | None:
        if self.paused:
            self.held_ticks += 1
            return None
        i = len(self.cycles)
        cycle = make_cycle(i)
        cycle["node"] = self.node
        if self._outage():
            cycle = _missed(cycle, 25 + i % 30)
        elif not self.release_ok:
            matched = cycle["matched"] // 3
            cycle = {**cycle, "matched": matched, "unmatched": cycle["orders"] - matched}
        self.cycles.append(cycle)
        return cycle

    def state(self) -> str:
        if self._outage():
            return "DOWN"
        if self.paused:
            return "QUIESCED"
        if self.lag_s > RPO_LIMIT_S or not self.release_ok:
            return "DEGRADED"
        return "HEALTHY"

    def summary(self) -> dict:
        missed = sum(c["missed"] for c in self.cycles)
        alerts = []
        if self.incident:
            alerts = list(self.incident["signals"]["logs"])
        return {
            "venue": "Smart Market (synthetic)",
            "node": self.node,
            "state": self.state(),
            "cycles": len(self.cycles),
            "matched": sum(c["matched"] for c in self.cycles),
            "unmatched": sum(c["unmatched"] for c in self.cycles),
            "missed_cutoffs": missed,
            "replica_lag_s": self.lag_s,
            "replica_lag_limit_s": RPO_LIMIT_S,
            "cycle_period_s": CYCLE_PERIOD_S,
            "paused": self.paused,
            "held_ticks": self.held_ticks,
            "incident": self.incident["id"] if self.incident else None,
            "incident_title": self.incident["title"] if self.incident else None,
            "alerts": alerts,
            "recent": self.cycles[-15:][::-1],
        }
