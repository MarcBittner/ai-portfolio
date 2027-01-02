"""The exact calculation: every way the buyers can answer, joined by equal states."""

import math
from collections.abc import Sequence

from .buyers import NEEDS, PROPOSAL, TALK, YES, Buyer

STAGE_CHANCE = {TALK: 0.1, NEEDS: 0.3, PROPOSAL: 0.5, YES: 0.8}
# Price in tenths of the Standard price, so that money stays in whole dollars.
TENTHS = {"quick": 6, "standard": 10, "deep": 18}
HOURS = {"quick": 26, "standard": 48, "deep": 92}
COSTS = {"quick": 2_500, "standard": 4_500, "deep": 8_000}
FIELD_WEEKS = {"quick": 1, "standard": 2, "deep": 3}
WEEKS, HOURS_PER_WEEK, HOUR_RATE, TARGET = 13, 32, 95, 150_000


def amount(buyer: Buyer, price: int) -> int:
    return price * TENTHS[buyer.study] // 10


def odds(buyer: Buyer, price: int, scale: float = 1.0) -> float:
    return STAGE_CHANCE[buyer.stage] * scale if price <= buyer.highest else 0.0


def queue(buyers: Sequence[Buyer]) -> list[Buyer]:
    # sorted() is stable: same decision week keeps the order of the list.
    return sorted(buyers, key=lambda b: b.week)


def weighted_pipeline(buyers: Sequence[Buyer], price: int) -> float:
    return math.fsum(amount(b, price) * odds(b, price) for b in buyers)


def quarter(
    buyers: Sequence[Buyer],
    price: int,
    *,
    hours_per_week: int = HOURS_PER_WEEK,
    end_hour: int | None = None,
    target: int = TARGET,
    scale: float = 1.0,
) -> dict:
    """Hours are counted on the expert's own clock: week w ends at hour w * hours_per_week."""
    end = WEEKS * hours_per_week if end_hour is None else end_hour
    # State: (hour the expert is free, money delivered, money waiting, cost of delivered).
    states = {(0, 0, 0, 0): 1.0}
    waits = []
    for buyer in queue(buyers):
        p = odds(buyer, price, scale)
        if p == 0:
            continue
        money, cost = amount(buyer, price), COSTS[buyer.study]
        hours, field = HOURS[buyer.study], FIELD_WEEKS[buyer.study] * hours_per_week
        earliest = buyer.week * hours_per_week
        nxt: dict[tuple, float] = {}
        for state, q in states.items():
            nxt[state] = nxt.get(state, 0.0) + q * (1 - p)
            free, delivered, waiting, spent = state
            start = max(free, earliest)
            done = start + hours
            if done <= end and start + field <= end:
                key = (done, delivered + money, waiting, spent + cost)
            else:
                # Past the end every later study waits too, so all later hours are one state.
                key = (min(done, end + 1), delivered, waiting + money, spent)
                waits.append(q * p)
            nxt[key] = nxt.get(key, 0.0) + q * p
        states = nxt

    delivered = math.fsum(q * s[1] for s, q in states.items())
    waiting = math.fsum(q * s[2] for s, q in states.items())
    cost = math.fsum(q * s[3] for s, q in states.items())
    pay = WEEKS * hours_per_week * HOUR_RATE
    return {
        "total": math.fsum(states.values()),
        "chance": math.fsum(q for s, q in states.items() if s[1] >= target),
        "reachable": max(s[1] for s in states),
        "delivered": delivered,
        "waiting": waiting,
        "cost": cost,
        "pay": pay,
        "left": delivered - cost - pay,
        "studies_waiting": math.fsum(waits),
        "buyers_in": sum(price <= b.highest for b in buyers),
        "states": len(states),
    }
