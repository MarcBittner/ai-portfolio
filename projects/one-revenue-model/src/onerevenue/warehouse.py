"""Raw loads, the dbt build, the publish gate and the incident investigator."""

import datetime as dt
import os
import threading
from pathlib import Path

import duckdb

from .data import END, MONTHS, SCHEMA, generate, money
from .dbtlite import Project
from .reports import compare

BAD_BATCH = "incident load"

FAULTS = {
    "erp_resend": "ERP sends last week's invoices twice",
    "bad_refunds": "Refund export flips the sign of new rows",
    "late_file": "Marketplace file for the last three days is missing",
}


def dbt_dir() -> Path:
    return Path(os.environ.get("DBT_DIR") or Path(__file__).parents[2] / "dbt")


class Warehouse:
    def __init__(self):
        self.lock = threading.Lock()
        self.project = Project(dbt_dir())
        self.reset()

    def reset(self):
        self.wh = duckdb.connect()
        self.wh.execute("create schema raw")
        for table, cols in SCHEMA.items():
            self.wh.execute(f"create table raw.{table} ({cols})")
        for table, rows in generate().items():
            self._insert(table, rows)
        self.wh.execute("create schema published")
        self.version, self.tests, self.blocked, self.fault = 0, [], None, None
        self.held_back: list[tuple] = []
        self.retired: set[str] = set()
        self.build()

    def _insert(self, table: str, rows: list[tuple]):
        # One statement per table: executemany is far too slow on a small host.
        marks = f"({', '.join('?' * len(rows[0]))})"
        self.wh.execute(f"insert into raw.{table} values {', '.join([marks] * len(rows))}",
                        [value for row in rows for value in row])

    def _total(self, schema: str):
        return self.wh.execute(f"select sum(net_revenue_usd) from {schema}.revenue_monthly where month = ?",
                               [MONTHS[-1]]).fetchone()[0]

    def build(self):
        self.project.build(self.wh)
        self.tests = self.project.test(self.wh)
        failed = [t for t in self.tests if t["failures"]]
        if failed:
            self.blocked = {"tests": failed, "would_publish_usd": float(self._total("build")),
                            "published_usd": float(self._total("published"))}
            return
        for name in self.project.order:
            self.wh.execute(f"create or replace table published.{name} as select * from build.{name}")
        self.version += 1
        self.blocked = None

    def break_feed(self, fault: str):
        if self.fault:
            raise ValueError("Fix the open incident first.")
        week = END - dt.timedelta(days=END.weekday())
        if fault == "erp_resend":
            self.wh.execute("insert into raw.erp_invoices select * replace (? as batch) from raw.erp_invoices "
                            "where invoice_date = ?", [BAD_BATCH, week])
        elif fault == "bad_refunds":
            self._insert("refunds", [(f"R-X{i}", "online store", END, money(-59.99 - i), BAD_BATCH)
                                     for i in range(40)])
        else:
            cutoff = END - dt.timedelta(days=2)
            self.held_back = self.wh.execute("select * from raw.market_orders where ordered_at::date >= ?",
                                             [cutoff]).fetchall()
            self.wh.execute("delete from raw.market_orders where ordered_at::date >= ?", [cutoff])
        self.fault = fault
        self.build()

    def investigate(self) -> dict:
        """Fixed queries, no model: what failed, which load brought it, what it would have done to the number."""
        if not self.blocked:
            raise ValueError("No incident is open.")
        delta = self.blocked["would_publish_usd"] - self.blocked["published_usd"]
        failed = ", ".join(t["test"] for t in self.blocked["tests"])
        q = lambda sql, *p: self.wh.execute(sql, list(p)).fetchone()
        if self.fault == "erp_resend":
            n, usd = q("select count(*), sum(amount_usd - deduction_usd) from raw.erp_invoices where batch = ?",
                       BAD_BATCH)
            cause = f"{n} invoices worth ${usd:,.2f} arrived a second time with the same invoice numbers."
            fix = "Set the second load aside and rebuild."
        elif self.fault == "bad_refunds":
            n, usd = q("select count(*), sum(amount_usd) from raw.refunds where batch = ?", BAD_BATCH)
            cause = f"{n} refunds arrived with negative amounts (${usd:,.2f}), which would add to revenue."
            fix = "Set the load aside and ask the source to export it again."
        else:
            newest = q("select max(ordered_at)::date from raw.market_orders")[0]
            cause = (f"The newest marketplace sale is {newest}; the store has sales through {END}. "
                     f"{len(self.held_back)} orders are missing.")
            fix = "Load the re-sent file and rebuild."
        return {"failed": failed, "cause": cause, "fix": fix, "month": MONTHS[-1],
                "impact_usd": round(delta, 2)}

    def apply_fix(self):
        if not self.fault:
            raise ValueError("No incident is open.")
        if self.fault == "late_file":
            self._insert("market_orders", self.held_back)
        else:
            for table in ("erp_invoices", "refunds"):
                self.wh.execute(f"delete from raw.{table} where batch = ?", [BAD_BATCH])
        self.fault, self.held_back = None, []
        self.build()

    def retire(self, key: str, month: str):
        if self.blocked:
            raise ValueError("Tests are failing. Fix the incident before moving a report.")
        card = next(c for c in compare(self.wh, month, self.retired) if c["key"] == key)
        if abs(card["unexplained_usd"]) >= 0.005:
            raise ValueError("Part of the difference is unexplained.")
        self.retired.add(key)

    def state(self, month: str) -> dict:
        return {
            "months": MONTHS, "month": month, "version": self.version, "fault": self.fault, "faults": FAULTS,
            "tests_total": len(self.tests), "tests_failed": sum(bool(t["failures"]) for t in self.tests),
            "blocked": self.blocked and {
                **self.blocked,
                "tests": [{"test": t["test"], "failures": t["failures"],
                           "rows": [{k: str(v) for k, v in r.items()} for r in t["rows"][:3]]}
                          for t in self.blocked["tests"]],
            },
            "reports": compare(self.wh, month, self.retired),
        }
