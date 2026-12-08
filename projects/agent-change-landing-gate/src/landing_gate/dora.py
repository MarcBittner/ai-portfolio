"""Pipeline-health view: a seeded 30-day simulation of the change stream, PR-only versus the gate.

Everything here is a model on synthetic history. The reviewer miss rate and review
capacity are assumptions the visitor can change; the lane mix comes from the policy.
"""
from __future__ import annotations

import random
import statistics

MIX = [("LAND_DIRECT", 0.25), ("AUTO_MERGE", 0.40), ("HUMAN_REVIEW", 0.15), ("BLOCK", 0.20)]
LANE_HOURS = {"LAND_DIRECT": 0.25, "AUTO_MERGE": 1.5, "BLOCK": 7.5}
CAPACITY = 4.4
DAYS = 30


def _lane(rng: random.Random) -> str:
    x, acc = rng.random(), 0.0
    for lane, p in MIX:
        acc += p
        if x < acc:
            return lane
    return MIX[-1][0]


def _queue(items: list[tuple[int, int]], cap: float) -> dict[int, float]:
    """FIFO review queue: items are (index, arrival day); returns lead time in hours per index."""
    lead: dict[int, float] = {}
    pending: list[tuple[int, int]] = []
    credit = 0.0
    by_day: dict[int, list[tuple[int, int]]] = {}
    for it in items:
        by_day.setdefault(it[1], []).append(it)
    for day in range(DAYS + 40):
        pending += by_day.get(day, [])
        credit += cap
        while pending and credit >= 1:
            idx, arr = pending.pop(0)
            lead[idx] = (day - arr) * 24 + 3.0
            credit -= 1
        if not pending and day >= DAYS:
            break
    return lead


def _pct(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(q * len(s)))], 1) if s else 0.0


def simulate(reviewer_miss: float = 0.2, capacity: float = CAPACITY, gate_recall: float = 1.0) -> dict:
    rng = random.Random(7)
    changes = []
    for day in range(DAYS):
        for _ in range(rng.randint(2, 7)):
            changes.append({"i": len(changes), "day": day, "lane": _lane(rng), "u": rng.random(), "fix_h": 2 + rng.random() * 4})
    base_lead = _queue([(c["i"], c["day"]) for c in changes], capacity)
    gate_lead = _queue([(c["i"], c["day"]) for c in changes if c["lane"] == "HUMAN_REVIEW"], capacity)

    def metrics(lead: dict[int, float], defect_lands) -> dict:
        landed = [c for c in changes if c["i"] in lead]
        fails = [c for c in landed if c["lane"] == "BLOCK" and defect_lands(c)]
        leads = [lead[c["i"]] for c in landed]
        return {"changes": len(changes), "landed": len(landed), "per_day": round(len(landed) / DAYS, 2), "lead_p50_h": _pct(leads, 0.5), "lead_p90_h": _pct(leads, 0.9),
                "cfr_pct": round(100 * len(fails) / len(landed), 1) if landed else 0.0,
                "mttr_h": round(statistics.median(c["fix_h"] for c in fails), 1) if fails else None, "failures": len(fails)}

    base = metrics(base_lead, lambda c: c["u"] < reviewer_miss)
    for c in changes:
        if c["lane"] in LANE_HOURS:
            gate_lead[c["i"]] = LANE_HOURS[c["lane"]]
    gate = metrics(gate_lead, lambda c: c["u"] >= gate_recall)
    return {"assumptions": {"reviewer_miss": reviewer_miss, "review_capacity_per_day": capacity, "days": DAYS, "gate_recall": gate_recall,
                            "lane_mix": dict(MIX), "note": "synthetic stream; BLOCK-lane changes carry a real defect; lane hours are fixed model inputs"},
            "pr_only": base, "with_gate": gate}
