"""Bronze -> silver -> gold in SQLite. Schemas are attached databases, so tables are addressed schema.table like Unity Catalog's catalog.schema.table."""

import re
import sqlite3

from lakehouse_agent import data

CATALOG = "demo"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$")

GOLD_VIEWS = {
    "account_health": """SELECT c.id AS account_id, c.plan, c.owner_email,
        COALESCE(SUM(CASE WHEN i.status='overdue' THEN i.amount END),0) AS overdue_amount,
        COUNT(DISTINCT t.ticket_id) AS tickets
        FROM silver.companies c LEFT JOIN silver.invoices i ON i.account_id=c.id
        LEFT JOIN silver.tickets t ON t.account_id=c.id GROUP BY c.id""",
    "weekly_ticket_volume": "SELECT week, COUNT(*) AS tickets FROM silver.tickets GROUP BY week ORDER BY week",
    "overdue_by_plan": """SELECT c.plan, ROUND(SUM(i.amount),2) AS overdue_amount, COUNT(*) AS invoices
        FROM silver.invoices i JOIN silver.companies c ON c.id=i.account_id WHERE i.status='overdue' GROUP BY c.plan ORDER BY overdue_amount DESC""",
}


def build(batches: int = 1) -> tuple[sqlite3.Connection, dict]:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    for s in ("bronze", "silver", "gold", "quarantine"):
        db.execute(f"ATTACH ':memory:' AS {s}")
    db.execute("CREATE TABLE bronze.hubspot_companies (id, name, plan, owner_email, updated_at, _batch)")
    db.execute("CREATE TABLE bronze.support_tickets (ticket_id, account_id, week, text, true_category)")
    db.execute("CREATE TABLE bronze.finance_invoices (invoice_id, account_id, amount, status, issued_week)")
    report = {"ingest": [], "expectations": []}
    for b in range(1, batches + 1):
        rows = data.companies(b)
        new = rows if b == 1 else rows[30:]
        db.executemany("INSERT INTO bronze.hubspot_companies VALUES (?,?,?,?,?,?)",
                       [(r["id"], r["name"], r["plan"], r["owner_email"], r["updated_at"], b) for r in new])
        report["ingest"].append({"source": "hubspot_companies", "batch": b, "rows": len(new),
                                 "mode": "full load" if b == 1 else "incremental from updated_at cursor 2026-10-01"})
    t, inv = data.tickets(), data.invoices()
    db.executemany("INSERT INTO bronze.support_tickets VALUES (?,?,?,?,?)", [(r["ticket_id"], r["account_id"], r["week"], r["text"], r["true_category"]) for r in t])
    db.executemany("INSERT INTO bronze.finance_invoices VALUES (?,?,?,?,?)", [(r["invoice_id"], r["account_id"], r["amount"], r["status"], r["issued_week"]) for r in inv])
    report["ingest"] += [{"source": "support_tickets", "batch": 1, "rows": len(t), "mode": "full load"},
                         {"source": "finance_invoices", "batch": 1, "rows": len(inv), "mode": "full load"}]

    for s in ("companies", "tickets", "invoices"):
        db.execute(f"CREATE TABLE quarantine.{s} (row_json, reason)")
    comp = db.execute("SELECT * FROM bronze.hubspot_companies ORDER BY _batch").fetchall()
    latest: dict = {}
    bad_id = bad_mail = 0
    for r in comp:
        if r["id"] is None:
            bad_id += 1
            db.execute("INSERT INTO quarantine.companies VALUES (?,?)", (str(tuple(r)), "id is null"))
        elif not EMAIL.match(r["owner_email"] or ""):
            bad_mail += 1
            db.execute("INSERT INTO quarantine.companies VALUES (?,?)", (str(tuple(r)), "owner_email invalid"))
        elif r["id"] not in latest or r["updated_at"] >= latest[r["id"]]["updated_at"]:
            latest[r["id"]] = r
    db.execute("CREATE TABLE silver.companies (id PRIMARY KEY, name, plan, owner_email, updated_at)")
    db.executemany("INSERT INTO silver.companies VALUES (?,?,?,?,?)", [(r["id"], r["name"], r["plan"], r["owner_email"], r["updated_at"]) for r in latest.values()])
    db.execute("CREATE TABLE silver.tickets AS SELECT ticket_id, account_id, week, text, true_category FROM bronze.support_tickets WHERE account_id IN (SELECT id FROM silver.companies)")
    db.execute("INSERT INTO quarantine.tickets SELECT ticket_id||'|'||account_id, 'account_id not in silver.companies' FROM bronze.support_tickets WHERE account_id NOT IN (SELECT id FROM silver.companies)")
    db.execute("CREATE TABLE silver.invoices AS SELECT * FROM bronze.finance_invoices WHERE amount > 0 AND account_id IN (SELECT id FROM silver.companies)")
    db.execute("INSERT INTO quarantine.invoices SELECT invoice_id||'|'||amount, 'amount <= 0 or unknown account' FROM bronze.finance_invoices WHERE NOT (amount > 0 AND account_id IN (SELECT id FROM silver.companies))")
    for name, sql in GOLD_VIEWS.items():
        db.execute(f"CREATE TABLE gold.{name} AS {sql}")

    def q(tbl: str) -> int:
        return db.execute(f"SELECT COUNT(*) FROM quarantine.{tbl}").fetchone()[0]

    dup = db.execute("SELECT COUNT(*) FROM bronze.hubspot_companies").fetchone()[0] - bad_id - bad_mail - len(latest)
    report["expectations"] = [
        {"table": "silver.companies", "rule": "id is not null", "failed": bad_id, "action": "quarantine"},
        {"table": "silver.companies", "rule": "owner_email is a valid address", "failed": bad_mail, "action": "quarantine"},
        {"table": "silver.companies", "rule": "one row per id, newest updated_at wins", "failed": dup, "action": "merge (older version dropped)"},
        {"table": "silver.tickets", "rule": "account exists in silver.companies", "failed": q("tickets"), "action": "quarantine"},
        {"table": "silver.invoices", "rule": "amount > 0 and account exists", "failed": q("invoices"), "action": "quarantine"},
    ]
    report["tables"] = {f"{CATALOG}.{s}.{n}": db.execute(f"SELECT COUNT(*) FROM {s}.{n}").fetchone()[0]
                        for s, n in [("bronze", "hubspot_companies"), ("bronze", "support_tickets"), ("bronze", "finance_invoices"),
                                     ("silver", "companies"), ("silver", "tickets"), ("silver", "invoices")]}
    report["views"] = [f"{CATALOG}.gold.{n}" for n in GOLD_VIEWS]
    return db, report
