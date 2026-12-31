"""The nightly run: made-up connector loads, SQL transforms and checks in an in-memory SQLite warehouse."""
from __future__ import annotations

import sqlite3

NOW_HOUR = 6 * 24 + 6  # 06:00 on the seventh day
RETRIES = 2
REGIONS = ("west", "east", "central")

FAULTS = {
    "none": {"name": "A normal night", "fix": None},
    "short": {"name": "Price list sync reports success but brings 12% of the rows", "fix": "full_resync"},
    "stale": {"name": "Order sync was paused and nothing errored", "fix": "resume_sync"},
    "auth": {"name": "CRM service account secret expired", "fix": "rotate_secret"},
    "rename": {"name": "Distributor renamed unit_cost to cost_usd", "fix": "map_column"},
    "dupes": {"name": "Order system replayed yesterday's batch", "fix": "dedupe"},
    "blip": {"name": "CRM API answers 503 once", "fix": None},
}
FIXES = {
    "full_resync": "Re-sync the price list from the start",
    "resume_sync": "Resume the order connector and sync",
    "rotate_secret": "Rotate the CRM secret in the vault",
    "map_column": "Map cost_usd to unit_cost in staging",
    "dedupe": "Keep the latest copy of each order in staging",
}

# id, kind, depends on, owner, recovery step
TASKS = [
    ("sync_erp_orders", "sync", [], "Data engineering", "Resume the connector, then run a sync. Re-runs are safe."),
    ("sync_crm_accounts", "sync", [], "RevOps", "Rotate the service account secret in the vault, then clear the task."),
    ("sync_price_list", "sync", [], "Supply chain analytics",
     "If rows are short, run a full historical re-sync."),
    ("stg_orders", "model", ["sync_erp_orders"], "Data engineering", "Deduplicate on order_id, keeping the last load."),
    ("stg_accounts", "model", ["sync_crm_accounts"], "Data engineering", "Clear the task after the sync is green."),
    ("stg_prices", "model", ["sync_price_list"], "Data engineering", "Map renamed source columns here, nowhere else."),
    ("fct_margin", "model", ["stg_orders", "stg_accounts", "stg_prices"], "Analytics engineering",
     "Clear after all three staging models pass."),
    ("powerbi_refresh", "publish", ["fct_margin"], "BI",
     "Runs only on a green mart. The report keeps yesterday's numbers until then."),
]
TABLES = {"sync_erp_orders": "raw_orders", "sync_crm_accounts": "raw_accounts", "sync_price_list": "raw_prices"}


def model_sql(task: str, fixes: set[str], fault: str) -> str:
    if task == "stg_orders":
        source = "raw_orders"
        if "dedupe" in fixes:
            source = ("(SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY batch DESC) AS n "
                      "FROM raw_orders) WHERE n = 1")
        return f"CREATE TABLE stg_orders AS SELECT order_id, account_id, sku, qty, unit_price FROM {source}"
    if task == "stg_accounts":
        return ("CREATE TABLE stg_accounts AS SELECT account_id, account_name, lower(region) AS region "
                "FROM raw_accounts")
    if task == "stg_prices":
        column = "cost_usd AS unit_cost" if fault == "rename" and "map_column" in fixes else "unit_cost"
        return f"CREATE TABLE stg_prices AS SELECT sku, {column} FROM raw_prices"
    return ("CREATE TABLE fct_margin AS SELECT o.order_id, a.account_name, a.region, o.sku, o.qty,\n"
            "  o.qty * o.unit_price AS revenue, o.qty * (o.unit_price - p.unit_cost) AS margin\n"
            "FROM stg_orders o JOIN stg_accounts a USING (account_id) JOIN stg_prices p USING (sku)")


def account_rows():
    return [(i, f"Sample account {i:02d}", REGIONS[i % 3].title()) for i in range(1, 31)]


def price_rows():
    return [(f"SKU-{i:03d}", 40 + i * 3 % 170) for i in range(1, 101)]


def order_rows():
    return [(1000 + i, i % 30 + 1, f"SKU-{i * 7 % 100 + 1:03d}", i % 5 + 1, 60 + (i * 7 % 100 + 1) * 3 % 170 + 15, 1)
            for i in range(240)]


EXPECTED = {"raw_orders": 240, "raw_accounts": 30, "raw_prices": 100}


def load(db: sqlite3.Connection, task: str, fault: str, fixes: set[str]) -> tuple[int, int]:
    """Returns (rows loaded, hour of the newest load)."""
    table, hour = TABLES[task], NOW_HOUR - 2
    if task == "sync_erp_orders":
        rows = order_rows()
        if fault == "dupes":
            rows += [(*r[:5], 2) for r in rows[-40:]]
        if fault == "stale" and "resume_sync" not in fixes:
            hour = NOW_HOUR - 31
        db.execute("CREATE TABLE raw_orders (order_id, account_id, sku, qty, unit_price, batch)")
    elif task == "sync_crm_accounts":
        rows = account_rows()
        db.execute("CREATE TABLE raw_accounts (account_id, account_name, region)")
    else:
        rows = price_rows()
        if fault == "short" and "full_resync" not in fixes:
            rows = rows[:12]
        cost = "cost_usd" if fault == "rename" else "unit_cost"
        db.execute(f"CREATE TABLE raw_prices (sku, {cost})")
    db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
    return len(rows), hour


def one(db: sqlite3.Connection, sql: str) -> int:
    return db.execute(sql).fetchone()[0]


def check(name: str, sql: str, value, ok: bool) -> dict:
    return {"name": name, "sql": sql, "value": value, "ok": bool(ok)}


def checks_for(db: sqlite3.Connection, task: str, loaded: tuple[int, int] | None) -> list[dict]:
    if loaded:
        _, hour = loaded
        table = TABLES[task]
        age = NOW_HOUR - hour
        count = f"SELECT COUNT(*) FROM {table}"
        usual = EXPECTED[table]
        n = one(db, count)
        return [
            check("freshness: newest load 24 h old or less", "SELECT MAX(_synced_at) (connector log)", f"{age} h",
                  age <= 24),
            check(f"volume: within 30% of the usual {usual} rows", count, f"{n} rows", abs(n - usual) <= usual * 0.3),
        ]
    if task == "stg_orders":
        sql = "SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM stg_orders"
        n = one(db, sql)
        return [check("unique: order_id", sql, f"{n} duplicates", n == 0)]
    if task == "stg_accounts":
        sql = "SELECT COUNT(*) FROM stg_accounts WHERE region NOT IN ('west','east','central')"
        n = one(db, sql)
        return [check("accepted values: region", sql, f"{n} bad", n == 0)]
    if task == "stg_prices":
        sql = "SELECT COUNT(*) FROM stg_prices WHERE unit_cost IS NULL"
        n = one(db, sql)
        return [check("not null: unit_cost", sql, f"{n} nulls", n == 0)]
    if task == "fct_margin":
        sql = "SELECT (SELECT COUNT(*) FROM stg_orders) - (SELECT COUNT(*) FROM fct_margin)"
        n = one(db, sql)
        return [check("no order lost or multiplied by the joins", sql, f"{n} rows apart", n == 0)]
    return []


def run(fault: str = "none", fixes: list[str] | None = None, db: sqlite3.Connection | None = None) -> dict:
    chosen = set(fixes or [])
    db = db or sqlite3.connect(":memory:")
    state: dict[str, str] = {}
    tasks = []
    for name, kind, deps, owner, recovery in TASKS:
        t = {"id": name, "kind": kind, "after": deps, "owner": owner, "recovery": recovery,
             "attempts": 0, "log": [], "checks": [], "sql": None}
        tasks.append(t)
        blocked = [d for d in deps if state[d] != "success"]
        if blocked:
            state[name] = t["state"] = "upstream_failed"
            t["log"] = [f"not run: {', '.join(blocked)} did not succeed"]
            continue
        t["attempts"] = 1
        loaded, error = None, None
        if name == "sync_crm_accounts" and fault == "auth" and "rotate_secret" not in chosen:
            t["attempts"] = RETRIES + 1
            t["log"] = [f"attempt {i}: 401 invalid_client (secret expired)" for i in range(1, RETRIES + 2)]
            error = "authentication failed"
        else:
            if name == "sync_crm_accounts" and fault == "blip":
                t["attempts"] = 2
                t["log"] = ["attempt 1: 503 service unavailable, retry in 60 s"]
            try:
                if kind == "sync":
                    loaded = load(db, name, fault, chosen)
                    t["log"].append(f"attempt {t['attempts']}: loaded {loaded[0]} rows")
                elif kind == "model":
                    t["sql"] = model_sql(name, chosen, fault)
                    db.execute(t["sql"])
                    n = one(db, f"SELECT COUNT(*) FROM {name}")
                    t["log"].append(f"built {name}: {n} rows")
                else:
                    t["log"].append("Power BI dataset refresh requested")
            except sqlite3.Error as exc:
                error = f"SQL error: {exc}"
                t["log"].append(error)
        if not error:
            t["checks"] = checks_for(db, name, loaded)
            error = "; ".join(c["name"] for c in t["checks"] if not c["ok"]) or None
        state[name] = t["state"] = "failed" if error else "success"
    failed = [t["id"] for t in tasks if t["state"] == "failed"]
    held = [t["id"] for t in tasks if t["state"] == "upstream_failed"]
    alerts = [{"task": t["id"], "owner": t["owner"],
               "text": f"{t['id']} failed: " + ("; ".join(f"{c['name']} (got {c['value']})" for c in t["checks"]
                                                           if not c["ok"]) or t["log"][-1]),
               "next": t["recovery"]} for t in tasks if t["state"] == "failed"]
    return {"fault": fault, "tasks": tasks, "failed": failed, "held": held, "alerts": alerts,
            "report": "refreshed 06:00 today" if state["powerbi_refresh"] == "success"
            else "held: still showing yesterday's numbers"}


def downstream(start: list[str]) -> list[str]:
    seen = set(start)
    for name, _, deps, _, _ in TASKS:
        if seen.intersection(deps):
            seen.add(name)
    return [t[0] for t in TASKS if t[0] in seen]


def recover(fault: str, fix: str) -> dict:
    before = run(fault)
    after = run(fault, [fix])
    cleared = downstream(before["failed"])
    worked = not after["failed"]
    if not before["failed"]:
        verdict = "Nothing had failed, so there was nothing to recover."
    elif worked:
        verdict = f"Recovered. Cleared {len(cleared)} tasks; {len(TASKS) - len(cleared)} did not need to run again."
    else:
        verdict = "Still failing. That step does not touch the cause; read the alert and the log."
    return {**after, "cleared": cleared, "recovered": worked, "verdict": verdict}


def runbook(fault: str, fix: str | None) -> str:
    before = run(fault)
    lines = [f"# Incident note: {FAULTS[fault]['name']}", "", "All data here is made up.", "", "## What alerted"]
    lines += [f"- {a['text']} (owner: {a['owner']})" for a in before["alerts"]] or ["- Nothing."]
    held = ", ".join(before["held"]) or "none"
    lines += ["", "## Effect downstream", f"- Tasks held: {held}", f"- Power BI report: {before['report']}", ""]
    if fix:
        after = recover(fault, fix)
        lines += ["## What was done", f"- {FIXES[fix]}", f"- {after['verdict']}", f"- Report: {after['report']}", ""]
    lines += ["## Ownership and recovery steps", "", "| Task | Owner | Recovery |", "|---|---|---|"]
    lines += [f"| {n} | {o} | {r} |" for n, _, _, o, r in TASKS]
    return "\n".join(lines) + "\n"
