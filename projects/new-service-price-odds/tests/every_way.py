"""The slow second program: try every way the answers can fall, one quarter at a time.

It shares the buyers with the app and nothing else, so that a mistake in one is unlikely
to be repeated in the other.
"""

import math
from itertools import product

CHANCE = {"first talk": 0.1, "needs agreed": 0.3, "proposal sent": 0.5, "said yes, not signed": 0.8}
TIMES_PRICE = {"quick": 6, "standard": 10, "deep": 18}  # tenths
HOURS = {"quick": 26, "standard": 48, "deep": 92}
COSTS = {"quick": 2_500, "standard": 4_500, "deep": 8_000}
FIELD_WEEKS = {"quick": 1, "standard": 2, "deep": 3}
TARGET = 150_000
EXPERT_PAY = 13 * 32 * 95


def queue_order(buyers):
    return [b for _, b in sorted(enumerate(buyers), key=lambda pair: (pair[1].week, pair[0]))]


def one_quarter(ordered, price, said_yes):
    expert_free = delivered = waiting = cost = 0
    for buyer, yes in zip(ordered, said_yes, strict=True):
        if not yes:
            continue
        money = price * TIMES_PRICE[buyer.study] // 10
        start = max(expert_free, buyer.week * 32)
        expert_free = start + HOURS[buyer.study]
        field_over = start + FIELD_WEEKS[buyer.study] * 32
        if expert_free <= 416 and field_over <= 416:
            delivered += money
            cost += COSTS[buyer.study]
        else:
            waiting += money
    return delivered, waiting, cost


def every_way(buyers, price, target=TARGET):
    ordered = queue_order(buyers)
    odds = [CHANCE[b.stage] if price <= b.highest else 0.0 for b in ordered]
    rows = []
    for said_yes in product((False, True), repeat=len(ordered)):
        p = math.prod(q if yes else 1 - q for q, yes in zip(odds, said_yes, strict=True))
        delivered, waiting, cost = one_quarter(ordered, price, said_yes)
        rows.append((p, delivered, waiting, cost))
    delivered = math.fsum(p * d for p, d, _, _ in rows)
    cost = math.fsum(p * c for p, _, _, c in rows)
    return {
        "ways": len(rows),
        "total": math.fsum(p for p, *_ in rows),
        "chance": math.fsum(p for p, d, _, _ in rows if d >= target),
        "delivered": delivered,
        "waiting": math.fsum(p * w for p, _, w, _ in rows),
        "left": delivered - cost - EXPERT_PAY,
    }
