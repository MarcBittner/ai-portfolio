"""Replays the deliveries up to a day into a fresh in-memory DuckDB, building earnings as each one lands."""

import duckdb

from . import data, sql

FIX = {
    "price": "Hold these rows and publish the rest, or load the brand's corrected file.",
    "unique": "Stop. An order would be paid twice: check the dedupe step before publishing.",
    "reconcile": "Tell finance which brand days differ before they invoice.",
    "rebuild": "Stop. Updating changed days gave a different answer from a full rebuild: rebuild everything.",
}


def _connect():
    con = duckdb.connect(":memory:")
    con.execute("SET threads = 1")
    con.execute("SET memory_limit = '128MB'")
    con.execute(sql.SCHEMA)
    _insert(con, "commission", [[b, r, p] for b, (r, p) in data.BRANDS.items()])
    _insert(con, "brand_report", data.generate()[3])
    con.execute(sql.ORDERS_VIEW)
    return con


def _insert(con, table, rows):
    """One statement per load; row-by-row inserts are many times slower in DuckDB."""
    if rows:
        columns = ", ".join("unnest(?)" for _ in rows[0])
        con.execute(f"INSERT INTO {table} SELECT {columns}", [list(c) for c in zip(*rows)])


def _one(con, query, params=None):
    return con.execute(query, params or []).fetchone()[0]


def _build(con, days):
    con.execute("DELETE FROM fact_earnings WHERE day IN (SELECT unnest(?::DATE[]))", [days])
    con.execute(sql.BUILD_DAYS, [days])
    return _one(con, "SELECT count(*) FROM orders WHERE CAST(ordered_at AS DATE) IN (SELECT unnest(?::DATE[]))", [days])


def _totals(con):
    rows = con.execute("SELECT day, round(sum(commission), 2) FROM fact_earnings GROUP BY day").fetchall()
    return {str(d): t for d, t in rows}


def _snapshot(con):
    return con.execute("SELECT * FROM fact_earnings ORDER BY order_id").fetchall()


def run(day: int, hold: bool = False, corrected: bool = False) -> dict:
    con = _connect()
    seq = 0
    before, changed, rows_incremental, delivered, duplicates = {}, [], 0, {}, 0
    for n in range(1, day + 1):
        clicks, orders, returns = data.batch(n, corrected)
        before = _totals(con)
        _insert(con, "clicks", clicks)
        known = {r[0] for r in con.execute("SELECT order_id FROM raw_orders").fetchall()}
        duplicates = len(orders) - len({o[1] for o in orders} - known)
        _insert(con, "raw_orders", [[seq + i, *o] for i, o in enumerate(orders)])
        seq += len(orders)
        _insert(con, "returns", returns)
        con.execute("DELETE FROM held")
        if hold:
            con.execute(f"INSERT INTO held SELECT order_id, seq FROM ({sql.PRICE_CHECK})")
        changed = sorted(str(r[0]) for r in con.execute(sql.CHANGED_DAYS, {"day": n}).fetchall())
        rows_incremental = _build(con, changed)
        delivered = {"clicks": len(clicks), "orders": len(orders), "returns": len(returns)}

    today = data.day_of(day)
    after = _totals(con)
    restated = [{"day": d, "was": before[d], "now": after.get(d, 0.0)}
                for d in sorted(before) if d != today and abs(before[d] - after.get(d, 0.0)) > 0.005]

    bad = con.execute(sql.PRICE_CHECK).fetchall()
    held = _one(con, "SELECT count(*) FROM held")
    unbuilt_bad = bad if not held else []
    dupes = con.execute(sql.UNIQUE_CHECK).fetchall()
    reconcile = [
        {"day": str(d), "brand": b, "brand_orders": bo, "our_orders": oo, "brand_sales": bs, "our_sales": os_,
         "gap": round(os_ - bs, 2)}
        for d, b, bo, oo, bs, os_ in con.execute(sql.RECONCILE, [today]).fetchall()
    ]
    creators = [dict(zip(("creator", "orders", "sales", "commission"), r))
                for r in con.execute(sql.CREATOR_EARNINGS).fetchall()]
    unattributed = _one(con, "SELECT count(*) FROM fact_earnings WHERE creator IS NULL")

    incremental = _snapshot(con)
    all_days = [str(r[0]) for r in con.execute("SELECT DISTINCT CAST(ordered_at AS DATE) FROM orders").fetchall()]
    con.execute("DELETE FROM fact_earnings")
    rows_full = _build(con, all_days)
    matches = _snapshot(con) == incremental

    short = [r for r in reconcile if abs(r["gap"]) > 0.005]
    example = f" Example: {bad[0][0]} is {bad[0][3]:,.2f}; {bad[0][2]} usually sells at about {bad[0][4]:,.0f}." \
        if bad else ""
    checks = [
        _check("price", "Order amounts are believable", "fail" if unbuilt_bad else ("warn" if held else "pass"),
               (f"{len(bad)} orders are more than 10 times the brand's usual price.{example}"
                + (" They are held out of earnings." if held else "")) if bad else "All amounts in range."),
        _check("unique", "No order is paid twice", "fail" if dupes else "pass",
               f"{duplicates} rows in today's file were already loaded; the newest copy of each order is used."
               if duplicates else "No order appears twice."),
        _check("reconcile", "Our sales match the brands' own reports", "warn" if short else "pass",
               f"{len(short)} of {len(reconcile)} brand days differ. See the table below." if short
               else f"All {len(reconcile)} brand days match to the cent."),
        _check("rebuild", "Updating changed days equals a full rebuild", "pass" if matches else "fail",
               "Compared row by row." if matches else "The two results differ."),
    ]
    con.close()
    return {
        "day": day, "date": today, "last_day": data.DAYS, "hold": hold, "corrected": corrected,
        "publish": not any(c["status"] == "fail" for c in checks),
        "delivered": delivered, "checks": checks, "restated": restated, "creators": creators,
        "reconcile": reconcile, "unattributed": unattributed, "held": held,
        "total_commission": round(sum(c["commission"] for c in creators), 2),
        "work": {"changed_days": changed, "rows_incremental": rows_incremental, "rows_full": rows_full,
                 "stored_days": len(all_days)},
        "can_correct": day >= data.CENTS_DAY,
    }


def _check(key, name, status, detail):
    return {"key": key, "name": name, "status": status, "detail": detail,
            "action": FIX.get(key, "") if status != "pass" else ""}
