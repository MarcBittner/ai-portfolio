"""Invented order lines from a made-up pump maker's ERP, three plants, September to November 2026."""
import random
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

MONTHS = ["2026-09", "2026-10", "2026-11"]
PLANTS = [("Toledo", "America/New_York"), ("Monterrey", "America/Monterrey"), ("Brno", "Europe/Prague")]
ITEMS = [("P-100", "Centrifugal pump", 1, 1240.0), ("S-20", "Seal kit", 24, 18.5),
         ("B-07", "Bearing set", 12, 42.0), ("I-55", "Impeller", 6, 165.0)]
CUSTOMERS = [("C01", "Lakeside Water District", 0), ("C02", "Norfield Foods", 0), ("C03", "Hallam Chemical", 0),
             ("C04", "Vesta Paper", 0), ("C90", "Own distribution company", 1)]


def lines() -> list[tuple]:
    """(line_id, plant, customer_id, item_id, qty, unit, unit_price, status, requested, confirmed, shipped_utc)"""
    rng = random.Random(7)
    out: list[tuple] = []

    def add(plant, tz, local: datetime, customer=None, item=None, boxed=None, status="Invoiced", late=None):
        code, _, per_box, price = item or rng.choice(ITEMS)
        boxed = per_box > 1 and (rng.random() < 0.15 if boxed is None else boxed)
        qty = rng.randint(1, 4) if boxed or per_box == 1 else rng.randint(5, 60)
        late = rng.random() < 0.08 if late is None else late
        confirmed = local.date() - timedelta(days=rng.randint(1, 3) if late else -rng.randint(0, 2))
        # customers often ask for an earlier date than the plant can confirm
        requested = confirmed - timedelta(days=rng.choice([0, 0, 0, 2, 4]))
        utc = local.replace(tzinfo=ZoneInfo(tz)).astimezone(ZoneInfo("UTC"))
        out.append((f"SO-{10001 + len(out)}", plant, customer or rng.choice(CUSTOMERS[:4])[0], code, qty,
                    "box" if boxed else "ea", price, status, requested.isoformat(), confirmed.isoformat(),
                    utc.strftime("%Y-%m-%d %H:%M")))

    for plant, tz in PLANTS:
        for month in (9, 10, 11):
            for _ in range(34):
                add(plant, tz, datetime(2026, month, rng.randint(2, 27), rng.randint(7, 17), rng.choice([0, 30])))
            day = datetime(2026, month, 1)
            add(plant, tz, day.replace(day=3, hour=10), customer="C90")
            add(plant, tz, day.replace(day=4, hour=11), status="Canceled")
            add(plant, tz, day.replace(day=5, hour=9), item=ITEMS[1], boxed=True)
        # night-shift shipments around month end, where UTC or a fixed offset gives the wrong date
        if plant == "Brno":
            add(plant, tz, datetime(2026, 10, 1, 4, 0), item=ITEMS[0], late=False)
            add(plant, tz, datetime(2026, 11, 1, 0, 30), item=ITEMS[0], late=False)
        else:
            for month in (9, 10):
                add(plant, tz, datetime(2026, month, 30 if month == 9 else 31, 22, 30), item=ITEMS[0], late=False)
                add(plant, tz, datetime(2026, month + 1, 1, 0, 20), item=ITEMS[3], late=False)
    return out
