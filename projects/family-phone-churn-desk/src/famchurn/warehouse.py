"""Load the four exports into DuckDB, run the SQL models in order, check them, and publish only if nothing blocks."""

from datetime import date
from pathlib import Path

import duckdb

from . import seed

SQL = Path(__file__).parent / "sql"
TABLES = {
    "billing_subscriptions": "sub_id varchar, email varchar, plan varchar, started_on date, ended_on date, "
                             "end_reason varchar, price_cents integer",
    "crm_contacts": "contact_id varchar, email varchar, channel varchar, created_on date, churned_on date",
    "product_devices": "serial varchar, email varchar, activated_on date",
    "product_checkins": "serial varchar, month date, calls integer, answered integer",
    "marketing_spend": "month date, channel varchar, spend_cents bigint",
}
MIN_VOLUME = 0.8


def build(data: dict[str, list[tuple]], previous_rows: dict[str, int] | None = None):
    """Returns (connection, report). The connection is None when a blocking check fails."""
    con = duckdb.connect(":memory:")
    rows = {}
    for name, columns in TABLES.items():
        con.execute(f"create table raw_{name} ({columns})")
        cols = list(zip(*data[name])) if data[name] else []
        names = [c.split()[0] for c in columns.split(", ")]
        types = [c.split()[1] for c in columns.split(", ")]
        select = ", ".join(f"unnest(${i + 1}::{t}[]) as {n}" for i, (n, t) in enumerate(zip(names, types)))
        if cols:
            con.execute(f"insert into raw_{name} select {select}", [list(c) for c in cols])
        rows[name] = len(data[name])

    for folder in ("staging", "marts"):
        for path in sorted((SQL / folder).glob("*.sql")):
            con.execute(path.read_text())

    checks = []
    for path in sorted((SQL / "checks").glob("*.sql")):
        name, severity = path.stem.split(".")
        query = path.read_text()
        failing = con.execute(query.rstrip().rstrip(";")).fetchall()
        checks.append({"name": name, "severity": severity, "rule": query.splitlines()[0].lstrip("- "),
                       "failing": len(failing), "examples": [r[0] for r in failing[:3]], "sql": query})
    for name, before in (previous_rows or {}).items():
        short = rows[name] < before * MIN_VOLUME
        checks.append({"name": f"{name}_volume", "severity": "block",
                       "rule": f"{name}: at least 80% of the rows of the last good load",
                       "failing": before - rows[name] if short else 0, "examples": [], "sql": ""})

    blocked = any(c["failing"] and c["severity"] == "block" for c in checks)
    report = {"rows": rows, "checks": checks, "published": not blocked}
    return (None if blocked else con), report


class Warehouse:
    def __init__(self):
        self.reset()

    def reset(self):
        self.good = seed.generate()
        self.con, report = build(self.good)
        self.rows = report["rows"]
        self.runs = []
        self._log(report, "first load")

    def run(self, broken: bool = False):
        data = dict(self.good)
        if broken:
            data["billing_subscriptions"] = seed.broken_billing(data["billing_subscriptions"])
        con, report = build(data, self.rows)
        if con is not None:
            self.con, self.rows = con, report["rows"]
        self._log(report, "half-finished billing export" if broken else "nightly load")

    def _log(self, report, label):
        self.runs.insert(0, {"run": len(self.runs) + 1, "label": label, **report})
        del self.runs[8:]

    def query(self, sql: str, params: dict | None = None) -> list[dict]:
        cur = self.con.cursor().execute(sql, params or {})
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]


def metric_sql(name: str) -> str:
    return (SQL / "metrics" / f"{name}.sql").read_text()


LAST_MONTH = date(2026, 11, 1)
PRIOR_MONTH = date(2026, 10, 1)
