"""Loads the source files into the warehouse. All modelling is in sql/; this file orders it and guards it."""

from datetime import datetime
from pathlib import Path

import duckdb

from . import data

SQL = Path(__file__).parent / "sql"
EXPECTED = ["offer_id", "app_id", "lender", "apr", "offered_at"]
STEPS = ["quality", "dim_borrower", "fact_application", "fact_quote"]
STALE_HOURS = 24
STAGES = [("events", "stg_events"), ("offers", "stg_offers"), ("quotes", "stg_quotes"), ("borrowers", "stg_borrowers")]


class LoadError(Exception):
    pass


def model(name: str) -> str:
    return (SQL / f"{name}.sql").read_text()


class Warehouse:
    def __init__(self) -> None:
        self.db = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "96MB"})
        self.db.execute(model("schema"))
        self.runs: list[dict] = []
        self.mapped = False
        self.done = 0
        self._load(data.batch_one(), EXPECTED, crash=False)

    def rows(self, query: str, args: list | None = None) -> list[dict]:
        cur = self.db.execute(query, args or [])
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]

    def _count(self, table: str) -> int:
        return self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def run(self, crash: bool = False) -> dict:
        """Load the 2 March files. The lender renamed `apr` to `apr_pct` in this batch."""
        columns = ["offer_id", "app_id", "lender", "apr_pct", "offered_at"]
        return self._load(data.batch_two(), columns, crash)

    def map_column(self) -> None:
        self.mapped = True

    def _load(self, batch: dict, columns: list[str], crash: bool) -> dict:
        names = ["apr" if c == "apr_pct" and self.mapped else c for c in columns]
        missing = [c for c in EXPECTED if c not in names]
        if missing:
            extra = [c for c in names if c not in EXPECTED]
            return self._log("stopped", f"Lender offer file changed shape: expected column {', '.join(missing)}, "
                             f"got {', '.join(extra)}. Nothing was loaded.")
        before = (self._count("fact_application"), self._count("quarantine"))
        received = sum(len(batch[k]) for k, _ in STAGES)
        replayed = 0
        self.db.execute("BEGIN")
        try:
            for key, table in STAGES:
                self.db.execute(f"DELETE FROM {table}")
                marks = ",".join("?" * len(batch[key][0]))
                self.db.executemany(f"INSERT INTO {table} VALUES ({marks})", batch[key])
            for stage, seen, key in (("stg_events", "seen_event", "event_id"), ("stg_offers", "seen_offer", "offer_id")):
                replayed += self.db.execute(f"SELECT count(*) FROM {stage} WHERE {key} IN (SELECT {key} FROM {seen})").fetchone()[0]
            self.db.execute("DELETE FROM quarantine")
            for step in STEPS:
                self.db.execute(model(step))
                if crash and step == "dim_borrower":
                    raise LoadError("Worker lost after borrower history was written, before the fact tables.")
            through = {"application events": "stg_events", "lender offers": "stg_offers", "insurance quotes": "stg_quotes"}
            columns_at = {"stg_events": "event_at", "stg_offers": "offered_at", "stg_quotes": "quoted_at"}
            for source, table in through.items():
                self.db.execute(f"INSERT OR REPLACE INTO loaded SELECT ?, max({columns_at[table]}) FROM {table}", [source])
            self.db.execute("COMMIT")
        except LoadError as err:
            self.db.execute("ROLLBACK")
            return self._log("failed", f"{err} The whole load was rolled back.")
        except Exception:
            self.db.execute("ROLLBACK")
            raise
        self.done += 1
        added = self._count("fact_application") - before[0]
        return self._log("loaded", f"Read {received} rows, added {added} applications, skipped {replayed} already loaded, "
                         f"set aside {self._count('quarantine')} bad rows.")

    def _log(self, status: str, message: str) -> dict:
        entry = {"run": len(self.runs) + 1, "status": status, "message": message}
        self.runs.append(entry)
        return entry

    def freshness(self) -> list[dict]:
        out = []
        for row in self.rows("SELECT source, data_through FROM loaded ORDER BY source"):
            age = (data.NOW - row["data_through"]).total_seconds() / 3600
            out.append({"source": row["source"], "kind": data.SOURCES[row["source"]], "data_through": _fmt(row["data_through"]),
                        "age_hours": round(age), "stale": age > STALE_HOURS})
        return out

    def checks(self) -> list[dict]:
        tests = {
            "One row per application": "SELECT count(*) - count(DISTINCT app_id) FROM fact_application",
            "Every application has a borrower version": "SELECT count(*) FROM fact_application WHERE borrower_key IS NULL",
            "One current row per borrower": "SELECT count(*) FROM (SELECT borrower_id FROM dim_borrower WHERE is_current "
                                            "GROUP BY borrower_id HAVING count(*) > 1)",
            "No funding before application": "SELECT count(*) FROM fact_application WHERE funded_at < applied_at",
            "Every funded loan had an offer": "SELECT count(*) FROM fact_application WHERE funded_at IS NOT NULL AND offers = 0",
        }
        return [{"check": name, "failing_rows": self.db.execute(q).fetchone()[0]} for name, q in tests.items()]

    def report(self, history: str) -> list[dict]:
        join = {"as_applied": "d.borrower_key = f.borrower_key", "current": "d.borrower_id = f.borrower_id AND d.is_current"}[history]
        rows = self.rows(model("report").format(join=join))
        for r in rows:
            r["funded_amount"] = float(r["funded_amount"])
            r["avg_best_apr"] = None if r["avg_best_apr"] is None else float(r["avg_best_apr"])
        return rows

    def insurance(self) -> dict:
        r = self.rows("SELECT count(*) AS quotes, count(*) FILTER (WHERE bound) AS bound, "
                      "coalesce(sum(premium) FILTER (WHERE bound), 0) AS premium FROM fact_quote")[0]
        return {**r, "premium": float(r["premium"])}

    def state(self, history: str = "as_applied") -> dict:
        freshness = self.freshness()
        checks = self.checks()
        trusted = not any(f["stale"] for f in freshness) and not any(c["failing_rows"] for c in checks)
        changed = self.rows("SELECT borrower_id, credit_band, valid_from, valid_to FROM dim_borrower WHERE borrower_id IN "
                            "(SELECT borrower_id FROM dim_borrower GROUP BY borrower_id HAVING count(*) > 1) "
                            "ORDER BY borrower_id, valid_from")
        for r in changed:
            r["valid_from"] = "start" if r["valid_from"].year == 1900 else _fmt(r["valid_from"])
            r["valid_to"] = "now" if r["valid_to"] is None else _fmt(r["valid_to"])
        return {"trusted": trusted, "as_of": _fmt(data.NOW), "mapped": self.mapped, "freshness": freshness, "checks": checks,
                "report": self.report(history), "insurance": self.insurance(), "history": history, "borrower_history": changed,
                "quarantine": self.rows("SELECT * FROM quarantine ORDER BY source, record_id"), "runs": self.runs[::-1][:8]}


def _fmt(t: datetime) -> str:
    return f"{t.day} {t:%b %H:%M}"
