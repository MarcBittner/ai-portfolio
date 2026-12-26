"""A stand-in for the billing system. It keeps its own orders and can fail in the two ways a timeout can mean."""
from . import db


class Timeout(Exception):
    pass


class Conflict(Exception):
    pass


def create(key: str, account_id: int, seats: int, years: int, total_cents: int) -> dict:
    order = {"order_key": key, "account_id": account_id, "seats": seats, "years": years, "total_cents": total_cents}
    with db.connect() as c:
        fault = c.execute("DELETE FROM billing_faults WHERE account_id = ? RETURNING fault", (account_id,)).fetchall()
        lost = fault[0]["fault"] if fault else ""
        if lost != "order_lost":
            c.execute("INSERT INTO billing_orders VALUES (:order_key, :account_id, :seats, :years, :total_cents) "
                      "ON CONFLICT (order_key) DO NOTHING", order)
    if lost:
        raise Timeout
    saved = find(key)
    if saved != order:
        raise Conflict
    return saved


def find(key: str) -> dict | None:
    with db.connect() as c:
        row = c.execute("SELECT * FROM billing_orders WHERE order_key = ?", (key,)).fetchone()
    return dict(row) if row else None
