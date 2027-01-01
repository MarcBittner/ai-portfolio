"""One visitor's folder: the run database, and a separate ledger that stands in for the payment system."""

import sqlite3
from pathlib import Path

from .data import EARLIER_REFUNDS, ORDERS

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()


def connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def run_db(folder: Path) -> sqlite3.Connection:
    path = folder / "run.db"
    new = not path.exists()
    con = connect(path)
    if new:
        with con:
            con.executescript(SCHEMA)
            for order_id, customer, delivered, shipping, lines in ORDERS:
                con.execute("INSERT INTO orders VALUES (?,?,?,?)", (order_id, customer, delivered, shipping))
                for n, (item, price) in enumerate(lines, 1):
                    con.execute("INSERT INTO order_lines VALUES (?,?,?,?)", (order_id, n, item, price))
            con.executemany("INSERT INTO earlier_refunds VALUES (?,?,?)", EARLIER_REFUNDS)
    return con


def ledger_db(folder: Path) -> sqlite3.Connection:
    con = connect(folder / "ledger.db")
    con.execute(
        "CREATE TABLE IF NOT EXISTS payments (idem_key TEXT PRIMARY KEY, run_id INTEGER, request_id INTEGER,"
        " order_id TEXT, amount_cents INTEGER)"
    )
    return con


def pay(folder: Path, run_id: int, request_id: int, order_id: str, amount_cents: int) -> None:
    """The key is the run and the request, so a step that runs twice pays once."""
    con = ledger_db(folder)
    with con:
        con.execute(
            "INSERT INTO payments VALUES (?,?,?,?,?) ON CONFLICT(idem_key) DO NOTHING",
            (f"{run_id}:{request_id}", run_id, request_id, order_id, amount_cents),
        )
    con.close()


def sender_orders(con: sqlite3.Connection, customer: str | None) -> list[dict]:
    """The lookup tool: a sender's orders, or every order when no sender is given."""
    where, args = ("WHERE o.customer = ?", (customer,)) if customer else ("", ())
    rows = con.execute(
        "SELECT o.order_id, o.customer, o.delivered_on, o.shipping_cents, l.line, l.item, l.price_cents,"
        " r.refunded_on FROM orders o JOIN order_lines l USING (order_id)"
        f" LEFT JOIN earlier_refunds r ON r.order_id = l.order_id AND r.line = l.line {where}"
        " ORDER BY o.order_id, l.line",
        args,
    ).fetchall()
    return [dict(row) for row in rows]
