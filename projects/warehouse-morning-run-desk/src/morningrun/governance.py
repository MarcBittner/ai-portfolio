"""Roles, row-level security and the release gate, all answered by SQL against the built warehouse."""
from __future__ import annotations

import sqlite3

from . import pipeline

OBJECTS = ("raw_orders", "stg_orders", "fct_margin")
ROLES = {
    "sales_west": {"name": "Sales rep, west", "human": True, "region": "west", "masked": True},
    "sales_east": {"name": "Sales rep, east", "human": True, "region": "east", "masked": True},
    "analyst": {"name": "Analyst", "human": True, "region": None, "masked": False},
    "svc_powerbi": {"name": "Power BI service account", "human": False, "region": None, "masked": False},
    "svc_ingest": {"name": "Ingestion service account", "human": False, "region": None, "masked": False},
}
GRANTS = {
    "sales_west": {"fct_margin": {"select"}},
    "sales_east": {"fct_margin": {"select"}},
    "analyst": {"fct_margin": {"select"}, "stg_orders": {"select"}},
    "svc_powerbi": {"fct_margin": {"select"}},
    "svc_ingest": {"raw_orders": {"insert"}},
}


def warehouse() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    pipeline.run("none", db=db)
    return db


def query(role: str, obj: str) -> dict:
    r = ROLES[role]
    if "select" not in GRANTS[role].get(obj, set()):
        return {"allowed": False, "sql": f"SELECT * FROM {obj}",
                "error": f"insufficient privileges: {role} has no SELECT on {obj}"}
    db = warehouse()
    cols = [c[1] for c in db.execute(f"PRAGMA table_info({obj})")]
    if r["masked"] and "margin" in cols:
        cols = ["NULL AS margin" if c == "margin" else c for c in cols]
    where = f" WHERE region = '{r['region']}'" if r["region"] and "region" in cols else ""
    sql = f"SELECT {', '.join(cols)} FROM {obj}{where}"
    cur = db.execute(sql + " ORDER BY order_id LIMIT 5")
    names = [d[0] for d in cur.description]
    return {"allowed": True, "sql": sql, "columns": names, "rows": [list(x) for x in cur],
            "visible": pipeline.one(db, f"SELECT COUNT(*) FROM ({sql})"),
            "total": pipeline.one(db, f"SELECT COUNT(*) FROM {obj}")}


def review_grant(role: str, obj: str, priv: str) -> dict:
    r = ROLES[role]
    findings = []
    if priv in GRANTS[role].get(obj, set()):
        return {"verdict": "no change", "findings": [f"{role} already has {priv.upper()} on {obj}."], "statement": None}
    if priv != "select" and obj != "raw_orders":
        findings.append(f"Writing to {obj} by hand breaks lineage: only the pipeline should write it.")
    if priv != "select" and r["human"]:
        findings.append("A person would get write access. Change the data through a reviewed model instead.")
    if not r["human"] and priv == "select" and obj != "fct_margin":
        findings.append("A service account would read below the mart. Give it only what its job reads.")
    if priv == "select" and r["region"] and obj != "fct_margin":
        findings.append(f"Row-level security sits on fct_margin. {obj} has no region column, "
                        "so this role would see every region.")
    if priv == "select" and r["masked"] and obj != "fct_margin":
        findings.append(f"{obj} shows unit_price, which lets a rep work back toward cost.")
    statement = f"GRANT {priv.upper()} ON {obj} TO ROLE {role};"
    return {"verdict": "refuse" if findings else "approve",
            "findings": findings or ["Within least privilege for this role."], "statement": statement}


CHANGES = {
    "add_sku_band": {
        "name": "Add a price band column",
        "sql": "SELECT m.*, CASE WHEN m.revenue > 500 THEN 'large' ELSE 'small' END AS band FROM fct_margin m",
    },
    "join_history": {
        "name": "Join price history without a date filter",
        "sql": ("SELECT m.order_id, m.account_name, m.region, m.sku, m.qty, m.revenue, m.margin\n"
                "FROM fct_margin m JOIN price_history h USING (sku)"),
    },
    "rename_margin": {
        "name": "Rename margin to gross_margin",
        "sql": ("SELECT order_id, account_name, region, sku, qty, revenue, margin AS gross_margin "
                "FROM fct_margin"),
    },
}
REPORT_COLUMNS = ("region", "revenue", "margin")


def release(change: str) -> dict:
    db = warehouse()
    db.execute("CREATE TABLE price_history AS SELECT sku, unit_cost, '2026-01-01' AS from_date FROM stg_prices "
               "UNION ALL SELECT sku, unit_cost - 2, '2025-01-01' FROM stg_prices WHERE sku < 'SKU-021'")
    db.execute(f"CREATE TABLE dev_fct_margin AS {CHANGES[change]['sql']}")
    cols = [c[1] for c in db.execute("PRAGMA table_info(dev_fct_margin)")]
    tests = []
    n_dev = pipeline.one(db, "SELECT COUNT(*) FROM dev_fct_margin")
    n_prod = pipeline.one(db, "SELECT COUNT(*) FROM fct_margin")
    tests.append(pipeline.check("row count matches prod", "SELECT COUNT(*) FROM dev_fct_margin",
                                f"{n_dev} against {n_prod}", n_dev == n_prod))
    sql = "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM dev_fct_margin"
    d = pipeline.one(db, sql)
    tests.append(pipeline.check("unique: order_id", sql, f"{d} duplicates", d == 0))
    r_dev = pipeline.one(db, "SELECT SUM(revenue) FROM dev_fct_margin")
    r_prod = pipeline.one(db, "SELECT SUM(revenue) FROM fct_margin")
    tests.append(pipeline.check("revenue total unchanged", "SELECT SUM(revenue) FROM dev_fct_margin",
                                f"{r_dev:,} against {r_prod:,}", r_dev == r_prod))
    missing = [c for c in REPORT_COLUMNS if c not in cols]
    tests.append(pipeline.check("Power BI report keeps its columns", "PRAGMA table_info(dev_fct_margin)",
                                "missing: " + ", ".join(missing) if missing else "all present", not missing))
    ok = all(t["ok"] for t in tests)
    return {"name": CHANGES[change]["name"], "sql": CHANGES[change]["sql"], "tests": tests, "promote": ok,
            "decision": "Stage tests pass: promote to prod after one reviewer signs." if ok
            else "Blocked at stage. Prod is unchanged."}
