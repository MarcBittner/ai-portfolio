"""Invented merchants and 90 days of their daily figures. The same seed gives the same figures."""
import random
from datetime import date, timedelta

DAYS = 90
START = date(2026, 1, 5)
FIRST = ["Alder", "Birch", "Cobalt", "Delta", "Ember", "Fjord", "Garnet", "Harbor", "Indigo", "Juniper", "Kestrel",
         "Lumen", "Meadow", "Nimbus", "Orchard", "Pebble", "Quartz", "Rowan", "Saffron", "Tundra", "Umber",
         "Vesper", "Willow", "Yarrow", "Zephyr"]
SECTOR = ["Furniture", "Electronics", "Travel", "Fashion", "Beauty", "Home"]

# id: (name, sector, onset day, what happened)
PLANTED = {
    "m01": ("Northgate Furnishings", "Furniture", 55, "Stopped shipping: disputes and missed first instalments climb."),
    "m02": ("Pixel Harbor Electronics", "Electronics", 62, "Fraud ring: orders jump and first instalments go unpaid."),
    "m03": ("Sunline Travel", "Travel", 48, "Trips cancelled: refunds climb."),
    "m04": ("Maple and Thread", "Fashion", 40, "Slow decline: missed first instalments creep up over six weeks."),
}
SALE = ("m05", "Glowhaus Beauty", "Beauty", 70)
NOTES = {**{k: v[3] for k, v in PLANTED.items()}, SALE[0]: "An honest ten-day sale: orders jump, nothing else moves."}
ONSET = {k: v[2] for k, v in PLANTED.items()}


def day_label(n):
    return (START + timedelta(days=n)).isoformat()


def _count(rng, n, rate):
    return sum(1 for _ in range(n) if rng.random() < rate)


def _series(rng, mid, base):
    rows = []
    for d in range(DAYS):
        orders = max(0, round(rng.gauss(base, base * 0.15)))
        late, refund, dispute = 0.045, 0.035, 0.006
        if mid == "m01" and d >= 55:
            late, dispute = 0.15, 0.05
        if mid == "m02" and d >= 62:
            orders, late = round(orders * 2.3), 0.24
        if mid == "m03" and d >= 48:
            refund = 0.22
        if mid == "m04" and d >= 40:
            late = 0.045 + 0.1 * min(1, (d - 40) / 42)
        if mid == SALE[0] and SALE[3] <= d < SALE[3] + 10:
            orders = round(orders * 2.6)
        rows.append({"orders": orders, "first_due": orders, "first_late": _count(rng, orders, late),
                     "refunds": _count(rng, orders, refund), "disputes": _count(rng, orders, dispute)})
    return rows


def sample():
    rng = random.Random(1907)
    named = [(k, v[0], v[1]) for k, v in PLANTED.items()] + [SALE[:3]]
    others = [(f"m{i + 6:02d}", f"{word} {SECTOR[i % 6]} Co", SECTOR[i % 6]) for i, word in enumerate(FIRST)]
    out = []
    for mid, name, sector in named + others:
        base = rng.randint(14, 60) if mid in ONSET or mid == SALE[0] else rng.randint(4, 60)
        out.append({"id": mid, "name": name, "sector": sector, "series": _series(rng, mid, base)})
    return out
