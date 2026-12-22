"""Order injection from a channel into the POS. Idempotent on the channel's order id."""
import psycopg

from . import rules


def receive(c: psycopg.Connection, channel_id: int, external_id: str, lines: list[tuple[int, int, int]]) -> int:
    seen = c.execute("SELECT id FROM orders WHERE channel_id = %s AND external_id = %s",
                     (channel_id, external_id)).fetchone()
    if seen:
        return seen["id"]
    markup = c.execute("SELECT markup_pct FROM channels WHERE id = %s", (channel_id,)).fetchone()["markup_pct"]
    items = {i["id"]: i for i in c.execute("SELECT * FROM items").fetchall()}
    rows = [{"item_id": i, "qty": q, "paid_cents": p} for i, q, p in lines]
    bad = rules.check_order(rows, items, markup)
    code, message, item_id = bad or (None, None, None)
    order_id = c.execute(
        "INSERT INTO orders (channel_id, external_id, status, error_code, error, item_id) "
        "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (channel_id, external_id) DO NOTHING RETURNING id",
        (channel_id, external_id, "rejected" if bad else "in_pos", code, message, item_id)).fetchone()
    if not order_id:
        return receive(c, channel_id, external_id, lines)
    for r in rows:
        c.execute("INSERT INTO order_lines (order_id, item_id, qty, paid_cents) VALUES (%s,%s,%s,%s)",
                  (order_id["id"], r["item_id"], r["qty"], r["paid_cents"]))
    return order_id["id"]
