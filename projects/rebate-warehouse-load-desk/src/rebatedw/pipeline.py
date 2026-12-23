import json
from functools import lru_cache
from pathlib import Path

import duckdb

from . import sources

SQL = Path(__file__).parent / "sql"
METHODS = ("merge", "append")
LATEST = "QUALIFY row_number() OVER (PARTITION BY line_hk ORDER BY seq DESC) = 1"
TABLES = {
    "landing": "landing", "ods": "ods", "hub_customer": "vault", "hub_contract": "vault",
    "hub_invoice_line": "vault", "link_line_contract": "vault", "sat_customer": "vault", "sat_contract": "vault",
    "sat_invoice_line": "vault", "dim_customer": "star", "dim_contract": "star", "fact_sale": "star",
}


def _script(con, name: str, batch: int, current: str) -> None:
    text = (SQL / name).read_text().replace("$current", current)
    body = "\n".join(line for line in text.splitlines() if not line.startswith("--"))
    for statement in filter(str.strip, body.split(";")):
        con.execute(statement.replace("$batch", str(int(batch))))


def build(batch: int, method: str = "merge") -> duckdb.DuckDBPyConnection:
    if batch not in sources.BATCHES or method not in METHODS:
        raise ValueError("unknown batch or method")
    con = duckdb.connect()
    con.execute("SET threads = 1")
    con.execute("SET memory_limit = '64MB'")
    _script(con, "01_tables.sql", 0, "")
    suffix = "" if method == "merge" else "_append"
    for n in range(1, batch + 1):
        con.executemany(
            "INSERT INTO landing VALUES (?, ?, ?, ?, ?, ?, ?)",
            [[e["batch"], e["seq"], e["system"], e["entity"], e["key"], e["op"], json.dumps(e["payload"])]
             for e in sources.events() if e["batch"] == n],
        )
        _script(con, f"02_ods{suffix}.sql", n, "")
        if method == "merge":
            _script(con, "03_vault.sql", n, "")
        else:
            _append_vault(con, n)
    _script(con, "04_star.sql", batch, LATEST if method == "merge" else "")
    return con


def _append_vault(con, batch: int) -> None:
    """Keys and contracts load as usual; invoice lines are appended without regard to what is already there."""
    text = (SQL / "03_vault.sql").read_text()
    head = text.split("INSERT INTO sat_invoice_line")[0]
    body = "\n".join(line for line in head.splitlines() if not line.startswith("--"))
    for statement in filter(str.strip, body.split(";")):
        con.execute(statement.replace("$batch", str(int(batch))))
    _script(con, "03_vault_append.sql", batch, "")


@lru_cache(maxsize=8)
def _loaded(batch: int, method: str) -> duckdb.DuckDBPyConnection:
    return build(batch, method)


def warehouse(batch: int, method: str) -> duckdb.DuckDBPyConnection:
    """A read cursor on the built warehouse; the small host is too slow to rebuild it for every click."""
    return _loaded(batch, method).cursor()


def rows(con, sql: str, *args) -> list[dict]:
    cur = con.execute(sql, list(args))
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def checks(con, batch: int) -> list[dict]:
    control = sources.control_total(batch)
    loaded = float(con.execute("SELECT coalesce(sum(amount), 0) FROM fact_sale").fetchone()[0])
    dupes = con.execute("SELECT count(*) FROM (SELECT line_id FROM fact_sale GROUP BY 1 HAVING count(*) > 1)")
    dupes = dupes.fetchone()[0]
    customers, tax_ids = con.execute("SELECT count(*), count(DISTINCT tax_id) FROM dim_customer").fetchone()
    held = [r[0] for r in con.execute(
        "SELECT DISTINCT line_id FROM fact_sale WHERE contract_version_key IS NULL ORDER BY 1").fetchall()]
    return [
        {"name": "Sales match the billing app's total", "status": "pass" if abs(loaded - control) < 0.005 else "fail",
         "detail": f"billing app {control:,.2f}; warehouse {loaded:,.2f}; difference {loaded - control:,.2f}"},
        {"name": "One fact row per invoice line", "status": "pass" if dupes == 0 else "fail",
         "detail": f"{dupes} invoice line(s) counted more than once"},
        {"name": "One customer row across apps", "status": "pass" if customers == tax_ids else "fail",
         "detail": f"{customers} customers from two apps' records"},
        {"name": "Every sale has a contract rate", "status": "warn" if held else "pass",
         "detail": f"held with no rebate until the contract arrives: {', '.join(held)}" if held else "none held"},
    ]


def report(con) -> list[dict]:
    return rows(con, """
        SELECT c.tax_id, c.customer_name, count(*) AS invoice_lines, sum(f.amount) AS sales,
          coalesce(sum(f.rebate), 0) AS rebate_owed,
          count(*) FILTER (WHERE f.contract_version_key IS NULL) AS held_lines
        FROM fact_sale f JOIN dim_customer c USING (customer_key)
        GROUP BY ALL ORDER BY c.customer_name""")


@lru_cache(maxsize=16)
def run(batch: int, method: str) -> dict:
    con = warehouse(batch, method)
    result = checks(con, batch)
    ok = all(c["status"] != "fail" for c in result)
    published_batch, published = batch, report(con)
    if not ok:
        published_batch, published = 0, []
        for earlier in range(batch - 1, 0, -1):
            previous = warehouse(earlier, method)
            if all(c["status"] != "fail" for c in checks(previous, earlier)):
                published_batch, published = earlier, report(previous)
                break
    layers = {}
    for table in TABLES:
        layers[table] = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    return {
        "batch": batch, "batch_name": sources.BATCHES[batch], "method": method, "checks": result,
        "published": published, "published_batch": published_batch, "blocked": not ok,
        "blocked_report": [] if ok else report(con), "counts": layers,
    }


def table(batch: int, method: str, name: str) -> list[dict]:
    if name not in TABLES:
        raise ValueError("unknown table")
    return rows(warehouse(batch, method), f"SELECT * FROM {name} ORDER BY ALL LIMIT 200")


def trace(batch: int, method: str, tax_id: str) -> dict:
    con = warehouse(batch, method)
    lines = rows(con, """
        SELECT f.line_id, f.sale_date, f.amount, f.contract_id, f.rebate_rate, f.rebate, d.valid_from AS rate_from
        FROM fact_sale f JOIN dim_customer c USING (customer_key)
        LEFT JOIN dim_contract d USING (contract_version_key)
        WHERE c.tax_id = ? ORDER BY f.sale_date, f.line_id""", tax_id)
    delivered = rows(con, """
        SELECT batch, seq, key AS line_id, op, CAST(payload->>'amount' AS DECIMAL(12,2)) AS amount,
          row_number() OVER (PARTITION BY key ORDER BY seq DESC, batch) AS newest
        FROM landing WHERE entity = 'invoice_line' AND payload->>'tax_id' = ?
        ORDER BY key, batch, seq""", tax_id)
    for d in delivered:
        newest = d.pop("newest") == 1
        if method == "append":
            d["outcome"] = "counted as a new sale"
        elif not newest:
            d["outcome"] = "ignored: repeat or replaced by a newer change"
        else:
            d["outcome"] = "cancelled: removed from sales" if d["op"] == "D" else "used"
    return {"lines": lines, "delivered": delivered}


def sql_files() -> dict[str, str]:
    return {p.name: p.read_text() for p in sorted(SQL.glob("*.sql"))}
