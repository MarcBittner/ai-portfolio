from __future__ import annotations

import json
import random
from typing import Any

from channelhub import adapters, db
from channelhub.adapters import product_json

LONG_TITLE = (
    "Hand-Woven Cotton Dish Towel Set, Natural Undyed, Eight Piece Gift Box With Recycled Packaging"
)

# sku, title, category, brand, color, material, weight_g, price_cents, qty
_ROWS: list[tuple[Any, ...]] = [
    ("LMP-101", "Brass Desk Lamp", "Lighting", "Brightwell Home", "brass", "metal", 1200, 4900, 10),
    ("LMP-102", "Walnut Floor Lamp", "Lighting", "Brightwell Home", "walnut", "wood", 4200, 12900, 14),
    ("LMP-103", "Linen Shade Pendant", "Lighting", "Brightwell Home", "natural", "linen", 900, 7400, 22),
    ("LMP-104", "Ceramic Table Lamp", "Lighting", "Brightwell Home", "white", "ceramic", 0, 6800, 18),
    ("LMP-105", "Oak Reading Lamp", "Lighting", "Brightwell Home", "oak", "wood", 2100, 8900, 9),
    ("LMP-106", "Matte Black Wall Sconce", "Lighting", "Brightwell Home", "black", "steel", 1500, 5400, 30),
    ("LMP-107", "Glass Dome Pendant", "Lighting", "Brightwell Home", "white", "glass", 2600, 9900, 12),
    ("LMP-108", "Brass Clip Light", "Lighting", "Brightwell Home", "brass", "metal", 700, 2900, 40),
    ("LMP-109", "Paper Lantern Lamp", "Lighting", "Brightwell Home", "white", "paper", 600, 3400, 25),
    ("LMP-110", "Arc Floor Lamp", "Lighting", "Brightwell Home", "black", "steel", 6800, 18900, 6),
    ("KIT-201", "Oak Cutting Board", "Kitchen", "Hearthcrest", "oak", "wood", 1800, 3900, 35),
    ("KIT-202", "Stoneware Mixing Bowl", "Kitchen", "Hearthcrest", "white", "stoneware", 1500, 3400, 28),
    ("KIT-203", LONG_TITLE, "Kitchen", "Hearthcrest", "natural", "cotton", 480, 2600, 50),
    ("KIT-204", "Walnut Serving Tray", "Kitchen", "Hearthcrest", "walnut", "wood", 1100, 5400, 16),
    ("KIT-205", "Enamel Dutch Oven", "Kitchen", "Hearthcrest", "blue", "enamel", 5200, 14900, 8),
    ("KIT-206", "Linen Apron", "Kitchen", "Hearthcrest", "natural", "linen", 240, 3200, 44),
    ("KIT-207", "Ash Grey Linen Napkins, Set of 4", "Kitchen", "Hearthcrest", "", "linen", 320, 2800, 38),
    ("KIT-208", "Brass Measuring Spoons", "Kitchen", "Hearthcrest", "brass", "metal", 260, 1900, 60),
    ("KIT-209", "Green Glazed Salt Cellar", "Kitchen", "Hearthcrest", "green", "ceramic", 380, 1600, 33),
    ("KIT-210", "Red Silicone Spatula Trio", "Kitchen", "Hearthcrest", "red", "silicone", 210, 1500, 70),
]

DRIFT_SEED = [
    ("LMP-103", "tallowpost", 3, 0),
    ("LMP-106", "meridian", -2, 0),
    ("KIT-205", "birchline", 0, 1500),
]


def upc_for(index: int, *, broken: bool = False) -> str:
    body = f"0360{index:07d}"
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(body))
    check = (10 - total % 10) % 10
    if broken:
        check = (check + 1) % 10
    return f"{body}{check}"


def products() -> list[dict[str, Any]]:
    out = []
    for i, (sku, title, cat, brand, color, material, weight, price, qty) in enumerate(_ROWS, 1):
        out.append(
            {
                "sku": sku, "title": title, "category": cat, "brand": brand,
                "upc": upc_for(2900 + i, broken=sku == "LMP-108"),
                "color": color, "material": material, "condition": "new",
                "weight_g": weight, "price_cents": price, "qty": qty,
            }
        )
    return out


def seeded_latencies() -> list[int]:
    rng = random.Random(7)
    lat = [int(rng.uniform(140, 1900)) for _ in range(149)]
    lat.append(21400)
    return lat


def seed_session(conn, sid: str) -> None:
    prods = products()
    results = adapters.validate_batch(prods)
    channels = adapters.channel_ids()
    for p in prods:
        conn.execute(
            """INSERT INTO products (sid, sku, title, category, brand, upc, color, material,
               condition, weight_g, price_cents, qty) VALUES
               (%(sid)s, %(sku)s, %(title)s, %(category)s, %(brand)s, %(upc)s, %(color)s,
                %(material)s, %(condition)s, %(weight_g)s, %(price_cents)s, %(qty)s)""",
            {**productjson.dumps(p), "sid": sid},
        )
        for ch in channels:
            issues = results[p["sku"]][ch]
            if issues:
                conn.execute(
                    """INSERT INTO listings (sid, sku, channel, status, error)
                       VALUES (%s, %s, %s, 'error', %s::jsonb)""",
                    (sid, p["sku"], ch, json.dumps(issues)),
                )
                conn.execute(
                    """INSERT INTO jobs (sid, sku, channel, status, attempts, seeded, finished_at,
                       latency_ms, error) VALUES (%s, %s, %s, 'error', 1, true, now(), 400, %s::jsonb)""",
                    (sid, p["sku"], ch, json.dumps(issues)),
                )
            else:
                conn.execute(
                    """INSERT INTO listings (sid, sku, channel, status, external_id, channel_qty,
                       channel_price_cents) VALUES (%s, %s, %s, 'live', %s, %s, %s)""",
                    (sid, p["sku"], ch, f"{ch}-{p['sku'].lower()}", p["qty"], p["price_cents"]),
                )
    for sku, ch, dq, dp in DRIFT_SEED:
        conn.execute(
            """UPDATE listings SET channel_qty = channel_qty + %s,
               channel_price_cents = channel_price_cents + %s
               WHERE sid = %s AND sku = %s AND channel = %s""",
            (dq, dp, sid, sku, ch),
        )
    for i, ms in enumerate(seeded_latencies()):
        conn.execute(
            """INSERT INTO jobs (sid, sku, channel, status, attempts, seeded, finished_at, latency_ms)
               VALUES (%s, '(history)', %s, 'done', 1, true, now(), %s)""",
            (sid, channels[i % len(channels)], ms),
        )
    db.audit(conn, sid, "seed", "session seeded: 20 synthetic products, 4 channels")
