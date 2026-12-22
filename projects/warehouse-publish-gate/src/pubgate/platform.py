"""One warehouse: sources, connector, write-audit-publish builds, lineage and role-based reads."""

import os
import threading
from pathlib import Path

import duckdb

from .connector import Connector, merge_sql
from .models import Project
from .source import COLUMNS, Source

FRESHNESS_SLA_MIN = {"creators": 1440, "campaigns": 1440, "posts": 30, "orders": 15}
ROLES = {
    "ai_agent": {"label": "AI agent", "datasets": ["campaign_performance", "creator_performance"],
                 "masked": ["email", "payout_usd"]},
    "analyst": {"label": "Analyst", "datasets": ["campaign_performance", "creator_performance", "stg_orders"],
                "masked": ["email"]},
    "finance": {"label": "Finance", "datasets": ["campaign_performance", "creator_performance", "stg_orders",
                                                 "raw.orders"], "masked": []},
}
DATASETS = ["campaign_performance", "creator_performance", "stg_orders", "raw.orders"]


def dbt_dir() -> Path:
    return Path(os.environ.get("DBT_DIR") or Path(__file__).resolve().parents[2] / "dbt")


class Platform:
    def __init__(self):
        self.lock = threading.Lock()
        self.project = Project(dbt_dir())
        self.reset()

    def reset(self) -> None:
        self.source = Source()
        self.wh = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "128MB"})
        self.connector = Connector(self.source, self.wh)
        for schema in ("published", "quarantine"):
            self.wh.execute(f"create schema {schema}")
        self.wh.execute("create table quarantine.rows (tbl varchar, id bigint, reason varchar)")
        self.tests: list[dict] = []
        self.published_version = 0
        self.log: list[str] = []
        self.connector.sync()
        self.build()
        self.log = ["Sample data loaded, synced and published as version 1."]

    def note(self, text: str) -> None:
        self.log = [text, *self.log][:12]

    def activity(self) -> None:
        self.source.hour_of_activity()
        self.note("An hour of activity in the operational database: views rose, 8 orders placed, 1 cancelled.")

    def bad_rows(self) -> None:
        self.source.bad_orders()
        self.note("Two bad orders written at the source: one for a post that does not exist, one negative.")

    def sync(self) -> None:
        results = self.connector.sync()
        if not results:
            self.note("Sync: nothing new in the change log.")
            return
        parts = [f"{r['table']} held" if r["held"] else f"{r['table']} {r['merged']} rows" for r in results]
        self.note("Sync: " + ", ".join(parts) + ".")

    def replay(self) -> None:
        results = self.connector.replay()
        read, merged = sum(r["read"] for r in results), sum(r["merged"] for r in results)
        self.note(f"Same batch delivered again: {read} changes read, {merged} rows changed.")

    def rename_column(self) -> None:
        self.source.rename_amount_column()
        self.note("The application team renamed orders.amount_usd to amount_cents.")

    def map_column(self) -> None:
        if not self.source.renamed():
            self.note("Nothing to map: the source still matches the contract.")
            return
        self.connector.mapped.add(("orders", "amount_cents"))
        self.connector.held.pop("orders", None)
        self.note("Mapping added: amount_cents / 100 loads as amount_usd. Press Sync changes to catch up.")

    def build(self) -> None:
        self.project.build(self.wh)
        self.tests = self.project.test(self.wh)
        failed = [t for t in self.tests if t["failures"]]
        if failed:
            self.note(f"Publish blocked: {len(failed)} tests failed. Readers stay on version {self.published_version}.")
            return
        self.wh.execute("begin")
        for name in self.project.order:
            self.wh.execute(f"create or replace table published.{name} as select * from build.{name}")
        self.wh.execute("commit")
        self.published_version += 1
        self.note(f"All {len(self.tests)} tests passed. Published version {self.published_version}.")

    def quarantine(self) -> None:
        bad = {}
        for test in self.tests:
            if test["model"] == "stg_orders":
                for row in test["rows"]:
                    bad[row["order_id"]] = test["test"]
        for order_id, reason in bad.items():
            self.wh.execute("insert into quarantine.rows values ('orders', ?, ?)", [order_id, reason])
            self.wh.execute("delete from raw.orders where id = ?", [order_id])
        if bad:
            self.note(f"{len(bad)} orders moved to quarantine. Press Build and publish again.")
        else:
            self.note("Nothing to quarantine: no failing order rows.")

    def _rows(self, sql: str) -> list[dict]:
        cursor = self.wh.execute(sql)
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, r)) for r in cursor.fetchall()]

    def query(self, role: str, dataset: str) -> dict:
        policy = ROLES[role]
        if dataset not in policy["datasets"]:
            self.note(f"Access denied: {policy['label']} asked for {dataset}.")
            return {"allowed": False, "reason": f"{policy['label']} may not read {dataset}.", "rows": []}
        table = dataset if dataset.startswith("raw.") else f"published.{dataset}"
        rows = self._rows(f"select * from {table} order by 1 desc limit 6")
        masked = [c for c in policy["masked"] if rows and c in rows[0]]
        for row in rows:
            for column in masked:
                row[column] = "masked"
        self.note(f"{policy['label']} read {dataset}" + (f" with {', '.join(masked)} masked." if masked else "."))
        return {"allowed": True, "version": self.published_version, "masked": masked, "rows": rows}

    def freshness(self) -> list[dict]:
        out = []
        for table in COLUMNS:
            pending = self.source.changes(table, self.connector.watermark[table])
            lag = self.source.now - pending[0][4] + 1 if pending else 0
            held = self.connector.held.get(table)
            status = "held" if held else "late" if lag > FRESHNESS_SLA_MIN[table] else "behind" if pending else "current"
            out.append({
                "table": table,
                "source_rows": self.source.db.execute(f"select count(*) from {table}").fetchone()[0],
                "warehouse_rows": self.wh.execute(f"select count(*) from raw.{table}").fetchone()[0],
                "waiting": len(pending), "lag_min": lag, "sla_min": FRESHNESS_SLA_MIN[table],
                "status": status, "problem": held,
            })
        return out

    def lineage(self) -> list[dict]:
        out = []
        for name in self.project.order:
            if self.project.layer[name] != "marts":
                continue
            feeds = {parent: self.project.upstream[parent] for parent in self.project.upstream[name]}
            nodes = {name, *feeds}
            out.append({"mart": name, "feeds": [f"{', '.join(raw)} → {stg}" for stg, raw in feeds.items()],
                        "tests": sum(t["model"] in nodes for t in self.tests)})
        return out

    def state(self) -> dict:
        return {
            "clock_min": self.source.now,
            "sources": self.freshness(),
            "tests": self.tests,
            "version": self.published_version,
            "campaigns": self._rows("select * from published.campaign_performance order by campaign_id"),
            "lineage": self.lineage(),
            "quarantine": self._rows("select * from quarantine.rows order by id"),
            "merge_sql": merge_sql("orders"),
            "log": self.log,
        }
