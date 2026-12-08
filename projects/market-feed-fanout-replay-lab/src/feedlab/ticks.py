"""Deterministic synthetic ticks for fictional symbols. `session()` builds a fixed
trading session with five injected data faults whose ground truth the detectors are scored on."""

from __future__ import annotations

import random
from dataclasses import dataclass

SYMBOLS = ["ACME", "BOLT", "CRUX", "DUNE", "ECHO", "FLUX"]
START_PRICE = {"ACME": 142.30, "BOLT": 58.10, "CRUX": 311.75, "DUNE": 22.40, "ECHO": 87.65,
               "FLUX": 466.20}
T0 = 1_796_000_000_000
SESSION_TICKS = 6000
SILENT_SYMBOL = "DUNE"
SILENT_FROM, SILENT_TO = 3000, 3800


class TickGen:
    def __init__(self, seed: int = 7):
        self.rng = random.Random(seed)
        self.px = dict(START_PRICE)
        self.ts = T0

    def next(self, symbol: str | None = None) -> dict:
        sym = symbol or self.rng.choice(SYMBOLS)
        self.ts += self.rng.randint(1, 20)
        self.px[sym] = round(self.px[sym] * (1 + self.rng.uniform(-0.0006, 0.0006)), 2)
        last = self.px[sym]
        half = round(self.rng.uniform(0.005, 0.015), 3)
        return {"sym": sym, "ts": self.ts, "bid": round(last - half, 3),
                "ask": round(last + half, 3), "last": last,
                "size": self.rng.choice([100, 100, 200, 300, 500, 1000])}


@dataclass(frozen=True)
class Fault:
    kind: str
    sym: str
    seq: int
    note: str


def session(seed: int = 7) -> tuple[list[dict], list[Fault]]:
    gen = TickGen(seed)
    ticks: list[dict] = []
    faults: list[Fault] = []
    last_seen: dict[str, int] = {}
    for seq in range(1, SESSION_TICKS + 1):
        if SILENT_FROM <= seq <= SILENT_TO:
            sym = gen.rng.choice([s for s in SYMBOLS if s != SILENT_SYMBOL])
            if seq == SILENT_FROM:
                before = last_seen[SILENT_SYMBOL]
                faults.append(Fault("silent_symbol", SILENT_SYMBOL, before,
                                    f"{SILENT_SYMBOL} stops publishing after seq {before}"))
        else:
            sym = None
        t = gen.next(sym)
        t["seq"] = seq
        last_seen[t["sym"]] = seq
        if seq == 1200:
            t["bid"], t["ask"] = round(t["last"] + 0.4, 3), round(t["last"] + 0.1, 3)
            faults.append(Fault("crossed_quote", t["sym"], seq, "bid above ask"))
        if seq == 2500:
            gen.px[t["sym"]] = t["last"] = round(t["last"] * 1.4, 2)
            t["bid"], t["ask"] = round(t["last"] - 0.01, 3), round(t["last"] + 0.01, 3)
            faults.append(Fault("price_spike", t["sym"], seq, "last jumps 40 percent"))
        if seq == 5200:
            t["ts"] -= 5000
            faults.append(Fault("out_of_order_time", t["sym"], seq, "timestamp 5 s in the past"))
        ticks.append(t)
        if seq == 4500:
            dup = dict(t)
            ticks.append(dup)
            faults.append(Fault("duplicate_seq", t["sym"], seq, "same sequence number sent twice"))
    return ticks, faults
