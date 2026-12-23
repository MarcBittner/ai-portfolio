"""The DuckDB warehouse: source tables, the SQL model over them, and checked vendor loads."""

from pathlib import Path

import duckdb

from . import data

HERE = Path(__file__).parent
CONTRACT = ["record_id", "company", "website", "intent_score"]


class Warehouse:
    def __init__(self) -> None:
        self.db = duckdb.connect(":memory:", config={"memory_limit": "128MB", "threads": 1})
        self.db.execute((HERE / "sources.sql").read_text())
        for table, rows in data.build().items():
            marks = ",".join("?" * len(rows[0]))
            self.db.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
        self.db.execute((HERE / "model.sql").read_text())
        self.loads = [{"file": "intent_2030-03-15.csv", "status": "loaded", "rows": self.count("intent_signals"),
                       "problems": []}]

    def rows(self, sql: str, args: list | None = None) -> list[dict]:
        cur = self.db.execute(sql, args or [])
        names = [c[0] for c in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def count(self, table: str) -> int:
        return self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def sample_file(self, kind: str) -> tuple[list[str], list[list]]:
        rows = [list(r.values()) for r in self.rows("SELECT * FROM intent_signals ORDER BY record_id")]
        if kind == "broken":
            return ["record_id", "company", "domain", "intent_score"], [[*r[:3], r[3] * 10] for r in rows[:9]]
        return list(CONTRACT), [[*r[:3], min(99, r[3] + 3)] for r in rows]

    def load_intent(self, kind: str) -> dict:
        columns, rows = self.sample_file(kind)
        problems = []
        if columns != CONTRACT:
            missing = sorted(set(CONTRACT) - set(columns))
            extra = sorted(set(columns) - set(CONTRACT))
            problems.append(f"Columns changed upstream: missing {', '.join(missing)}; new {', '.join(extra)}")
        have = self.count("intent_signals")
        if len(rows) < 0.8 * have:
            problems.append(f"Row count fell from {have} to {len(rows)} (more than 20%)")
        scores = [r[columns.index("intent_score")] for r in rows] if "intent_score" in columns else []
        out_of_range = sum(not 0 <= s <= 100 for s in scores)
        if out_of_range:
            problems.append(f"{out_of_range} intent scores are outside 0 to 100")
        if not problems:
            self.db.execute("BEGIN")
            self.db.execute("DELETE FROM intent_signals")
            self.db.executemany("INSERT INTO intent_signals VALUES (?,?,?,?)", rows)
            self.db.execute("COMMIT")
        result = {"file": "intent_broken.csv" if kind == "broken" else "intent_good.csv",
                  "status": "quarantined" if problems else "loaded", "rows": len(rows), "problems": problems}
        self.loads.insert(0, result)
        return result

    def checks(self) -> list[dict]:
        one = self.db.execute
        dup = one("SELECT count(*) - count(DISTINCT crm_id) FROM account_360").fetchone()[0]
        orphan = one("SELECT count(*) FROM subscriptions LEFT JOIN crm_accounts USING (crm_id) "
                     "WHERE crm_accounts.crm_id IS NULL").fetchone()[0]
        stale = (data.TODAY - one("SELECT max(week) FROM product_usage").fetchone()[0]).days
        waiting = one("SELECT count(*) FROM vendor_match WHERE crm_id IS NULL").fetchone()[0]
        return [
            {"check": "One row per account", "ok": dup == 0, "detail": f"{dup} duplicates"},
            {"check": "Every subscription has a CRM account", "ok": orphan == 0, "detail": f"{orphan} orphans"},
            {"check": "Product usage is under 8 days old", "ok": stale < 8, "detail": f"{stale} days old"},
            {"check": "Vendor records all matched", "ok": waiting == 0, "detail": f"{waiting} waiting for a person"},
        ]
