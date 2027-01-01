"""Totals per plant and month, old way against new way, line by line."""


def live(rows: list[dict]) -> dict[int, dict]:
    return {r["order_id"]: r for r in rows if not r["deleted"]}


def totals(rows: list[dict]) -> dict[tuple[str, str], dict]:
    out: dict[tuple[str, str], dict] = {}
    for row in live(rows).values():
        line = out.setdefault((row["plant"], row["month"]), {"orders": 0, "amount_cents": 0})
        line["orders"] += 1
        line["amount_cents"] += row["pieces"] * row["price_cents"]
    return out


def _brief(row: dict | None) -> dict | None:
    if row is None:
        return None
    return {"pieces": row["pieces"], "amount_cents": row["pieces"] * row["price_cents"]}


def compare(old: list[dict], new: list[dict], before: list[dict]) -> list[dict]:
    """One line per plant and month; a differing line carries the orders behind it."""
    was, left, right = totals(before), totals(old), totals(new)
    old_rows, new_rows = live(old), live(new)
    empty = {"orders": 0, "amount_cents": 0}
    lines = []
    for key in sorted(was.keys() | left.keys() | right.keys()):
        a, b = left.get(key, empty), right.get(key, empty)
        orders = []
        if a != b:
            for order_id in sorted(old_rows.keys() | new_rows.keys()):
                x, y = old_rows.get(order_id), new_rows.get(order_id)
                if (x or y)["plant"] == key[0] and (x or y)["month"] == key[1] and x != y:
                    orders.append({"order_id": order_id, "old": _brief(x), "new": _brief(y)})
        lines.append(
            {
                "plant": key[0],
                "month": key[1],
                "old": a,
                "new": b,
                "same": a == b,
                "changed_tonight": was.get(key, empty) != a,
                "orders": orders,
            }
        )
    return lines
