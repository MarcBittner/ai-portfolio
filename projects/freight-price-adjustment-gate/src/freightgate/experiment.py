"""Holdback experiment: hash-assigned arms, live margin and win-rate measurement."""
from __future__ import annotations

import math
import zlib
from dataclasses import dataclass, field

HOLDBACK = 0.5


def arm(adj_id: str, qid: int) -> str:
    return "treatment" if zlib.crc32(f"{adj_id}:{qid}".encode()) % 1000 < (1 - HOLDBACK) * 1000 else "control"


@dataclass
class Arm:
    n: int = 0
    won: int = 0
    profit: float = 0.0

    def add(self, won: bool, profit: float) -> None:
        self.n += 1
        self.won += won
        self.profit += profit if won else 0.0

    @property
    def win_rate(self) -> float:
        return self.won / self.n if self.n else 0.0

    @property
    def profit_per_quote(self) -> float:
        return self.profit / self.n if self.n else 0.0


@dataclass
class Experiment:
    adj_id: str
    arms: dict[str, Arm] = field(default_factory=lambda: {"control": Arm(), "treatment": Arm()})
    profits: dict[str, list[float]] = field(default_factory=lambda: {"control": [], "treatment": []})

    def add(self, which: str, won: bool, profit: float) -> None:
        self.arms[which].add(won, profit)
        self.profits[which].append(profit if won else 0.0)

    def summary(self) -> dict:
        c, t = self.arms["control"], self.arms["treatment"]
        z = 0.0
        if c.n > 1 and t.n > 1:
            vc, vt = _var(self.profits["control"]), _var(self.profits["treatment"])
            se = math.sqrt(vc / c.n + vt / t.n)
            z = (t.profit_per_quote - c.profit_per_quote) / se if se else 0.0
        verdict = "collecting"
        if min(c.n, t.n) >= 60:
            verdict = "keep" if z >= 1.64 else "revert" if z <= -1.64 else "inconclusive"
        return {"control": _arm(c), "treatment": _arm(t), "z": round(z, 2), "verdict": verdict}


def _var(xs: list[float]) -> float:
    m = sum(xs) / len(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def _arm(a: Arm) -> dict:
    return {"n": a.n, "win_rate": round(a.win_rate, 3), "profit_per_quote": round(a.profit_per_quote, 2)}
