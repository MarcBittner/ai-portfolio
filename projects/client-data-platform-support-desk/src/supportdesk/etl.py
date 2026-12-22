"""A metadata-driven loader: one set of SQL, steered by a control table. Bronze, silver, then a star schema."""
from __future__ import annotations

import sqlite3

from .clients import TODAY, YESTERDAY

COLUMNS = ("order_line_id", "store_id", "order_date", "modified_at", "amount")


class LoadError(Exception):
    pass


def _run(db: sqlite3.Connection, log: list, step: str, sql: str, params: tuple = ()) -> int:
    n = db.execute(sql, params).rowcount
    log.append({"step": step, "rows": max(n, 0), "sql": " ".join(sql.split())})
    return n


def _land(db: sqlite3.Connection, table: str, rows: list[dict]) -> list[str]:
    names = list(rows[0])
    db.execute(f"DROP TABLE IF EXISTS {table}")
    db.execute(f"CREATE TABLE {table} ({', '.join(names)})")
    db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(names))})", [tuple(r[n] for n in names) for r in rows])
    return names


def _load(db: sqlite3.Connection, log: list, client: dict, meta: dict, source: list[dict], since: str) -> None:
    present = _land(db, "src_extract", source)
    found = [c for c in meta["store_columns"] if c in present]
    if not found:
        raise LoadError(f"column {' / '.join(meta['store_columns'])} not found in source; it has: {', '.join(present)}")
    store = found[0]
    mark = meta["watermark_column"]
    if mark not in COLUMNS or meta["key_column"] not in COLUMNS:
        raise LoadError("control table names an unknown column")
    cutoff = since if mark == "order_date" else f"{since} 23:59" if since else ""
    select = f"SELECT order_line_id, {store} AS store_id, order_date, modified_at, amount FROM src_extract"
    db.execute("DROP TABLE IF EXISTS batch")
    _run(db, log, "bronze: copy new rows", f"CREATE TABLE batch AS {select} WHERE {mark} > ?", (cutoff,))
    _run(db, log, "bronze: append", "INSERT INTO bronze_orders SELECT * FROM batch")
    if meta["load_type"] == "merge":
        key = meta["key_column"]
        _run(db, log, "silver: merge (remove old versions)",
             f"DELETE FROM silver_orders WHERE {key} IN (SELECT {key} FROM batch)")
    _run(db, log, "silver: insert", "INSERT INTO silver_orders SELECT * FROM batch")
    for step in meta["steps"]:
        if step == "dim_store":
            names = dict(client["stores"])
            if since:
                names.update(client["new_stores"])
            sql = "INSERT OR IGNORE INTO dim_store (store_id, store_name) VALUES (?, ?)"
            added = db.executemany(sql, sorted(names.items())).rowcount
            log.append({"step": "gold: dim_store", "rows": added, "sql": sql})
        else:
            db.execute("DELETE FROM fact_sales")
            _run(db, log, "gold: fact_sales",
                 "INSERT INTO fact_sales SELECT s.order_line_id, d.store_key, s.order_date, s.amount "
                 "FROM silver_orders s JOIN dim_store d ON d.store_id = s.store_id")


def source_truth(client: dict) -> dict[str, dict]:
    """What the client's own system holds after today: the latest version of every order line."""
    latest = {}
    for row in client["day1"] + client["day2"]:
        fixed = {("store_id" if k == "store_code" else k): v for k, v in row.items()}
        latest[fixed["order_line_id"]] = fixed
    return latest


def pipeline(client: dict, meta: dict) -> dict:
    db = sqlite3.connect(":memory:")
    for t in ("bronze_orders", "silver_orders"):
        db.execute(f"CREATE TABLE {t} ({', '.join(COLUMNS)})")
    db.execute("CREATE TABLE dim_store (store_key INTEGER PRIMARY KEY AUTOINCREMENT, store_id TEXT UNIQUE, store_name TEXT)")
    db.execute("CREATE TABLE fact_sales (order_line_id, store_key, order_date, amount)")
    log: list = []
    error = None
    _load(db, [], client, dict(meta, store_columns=["store_id"], steps=["dim_store", "fact_sales"]), client["day1"], "")
    try:
        _load(db, log, client, meta, client["day2"], YESTERDAY)
    except LoadError as e:
        error = str(e)
    return {"checks": _checks(db, client, error), "log": log, "error": error, "by_store": _by_store(db), "db": db,
            "run_date": TODAY}


def _checks(db: sqlite3.Connection, client: dict, error: str | None) -> list[dict]:
    truth = source_truth(client)
    expected = round(sum(r["amount"] for r in truth.values()), 2)
    rows, total = db.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM fact_sales").fetchone()
    dupes = db.execute("SELECT COUNT(*) FROM (SELECT 1 FROM fact_sales GROUP BY order_line_id "
                       "HAVING COUNT(*) > 1)").fetchone()[0]
    loaded = {r[0] for r in db.execute("SELECT order_line_id FROM fact_sales")}
    missing = len(set(truth) - loaded)
    total = round(total, 2)
    return [
        {"name": "Load finished", "ok": error is None, "detail": error or "all steps ran"},
        {"name": "Total matches the source system", "ok": total == expected,
         "detail": f"report {total:,.2f}, source {expected:,.2f}"},
        {"name": "Every order line is in the report", "ok": missing == 0, "detail": f"{missing} missing of {len(truth)}"},
        {"name": "No order line counted twice", "ok": dupes == 0, "detail": f"{dupes} duplicated, {rows} rows"},
    ]


def _by_store(db: sqlite3.Connection) -> list[dict]:
    q = ("SELECT d.store_name, COUNT(*), ROUND(SUM(f.amount), 2) FROM fact_sales f "
         "JOIN dim_store d USING (store_key) GROUP BY d.store_name ORDER BY d.store_name")
    return [{"store": n, "lines": c, "total": t} for n, c, t in db.execute(q)]
