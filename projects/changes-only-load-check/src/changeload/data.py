"""The made-up order system: its orders, four nights of changes, and what it holds afterwards."""

import random
from dataclasses import dataclass

PLANTS = ["Harbor Plant", "Hill Plant", "North Plant", "River Plant"]
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
PRODUCTS = ["Bracket set", "Drive belt", "Pump housing", "Seal kit"]
STAGES = ["open", "shipped", "invoiced"]
ORDERS_PER_PLANT_MONTH = 50
FIRST_NIGHT_CHANGE = 9000

NIGHTS = {
    "normal": "A normal night",
    "late": "A change arrives after its own correction",
    "deleted": "An order is deleted in the order system",
    "twice": "The same changes are delivered twice",
}


@dataclass(frozen=True)
class Night:
    changes: list[dict]  # in the order they arrived
    focus: int  # the order the night is about


def before_rows() -> list[dict]:
    rng = random.Random(7)
    rows = []
    for month_index, month in enumerate(MONTHS):
        for plant in PLANTS:
            for _ in range(ORDERS_PER_PLANT_MONTH):
                recent = month_index >= 4
                rows.append(
                    {
                        "order_id": 1000 + len(rows),
                        "plant": plant,
                        "month": month,
                        "product": rng.choice(PRODUCTS),
                        "stage": rng.choice(STAGES) if recent else "invoiced",
                        "pieces": rng.randrange(5, 200, 5),
                        "price_cents": rng.randrange(400, 9000, 25),
                        "change_seq": 1000 + len(rows),
                        "deleted": False,
                    }
                )
    return rows


def change(row: dict, seq: int, op: str, **new) -> dict:
    """One change record. A delete carries the row as it last was."""
    return {**row, **new, "change_seq": seq, "op": op, "deleted": op == "delete"}


def night(name: str) -> Night:
    rows = before_rows()
    rng = random.Random(list(NIGHTS).index(name) + 11)
    focus = next(
        r
        for r in rows
        if r["plant"] == "River Plant" and r["month"] == "2026-11" and r["stage"] == "invoiced"
    )
    recent = [r for r in rows if r["month"] >= "2026-11" and r["order_id"] != focus["order_id"]]
    seq = FIRST_NIGHT_CHANGE
    changes = []
    for row in rng.sample(recent, 8):
        seq += 1
        stage = STAGES[min(STAGES.index(row["stage"]) + 1, 2)]
        changes.append(change(row, seq, "update", stage=stage, pieces=row["pieces"] + 5))
    for index in range(4):
        seq += 1
        new = {
            **rows[0],
            "order_id": 5000 + index,
            "plant": "River Plant" if index < 2 else PLANTS[index - 2],
            "month": "2026-12",
            "product": rng.choice(PRODUCTS),
            "stage": "open",
            "pieces": rng.randrange(5, 200, 5),
        }
        changes.append(change(new, seq, "insert"))

    older = change(focus, seq + 1, "update", pieces=focus["pieces"] + 40)
    newer = change(focus, seq + 2, "update", pieces=focus["pieces"] + 15)
    if name == "normal":
        changes += [older, newer]
    elif name == "late":
        changes = changes[:3] + [newer] + changes[3:] + [older]
    elif name == "deleted":
        changes += [older, change(older, seq + 2, "delete")]
    else:
        changes += [newer]
        changes += [dict(c) for c in changes[-5:]]
    for index, item in enumerate(changes):
        minutes = 60 + index * 7
        item["arrived"] = f"{minutes // 60:02d}:{minutes % 60:02d}"
    return Night(changes, focus["order_id"])


def apply_at_source(rows: list[dict], changes: list[dict]) -> list[dict]:
    """What the order system holds afterwards: every change in the order it was made."""
    held = {r["order_id"]: r for r in rows if not r["deleted"]}
    last = {r["order_id"]: r["change_seq"] for r in rows}
    for item in sorted(changes, key=lambda c: c["change_seq"]):
        key = item["order_id"]
        if item["change_seq"] <= last.get(key, 0):
            continue
        last[key] = item["change_seq"]
        if item["op"] == "delete":
            held.pop(key, None)
        else:
            held[key] = {k: v for k, v in item.items() if k not in ("op", "arrived")}
    return [held[k] for k in sorted(held)]
