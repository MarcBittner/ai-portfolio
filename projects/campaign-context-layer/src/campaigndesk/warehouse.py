"""Runs the dbt project's models and tests on DuckDB, publishing gold only when every test passes."""
import datetime as dt
import os
import re
import threading
from pathlib import Path

import duckdb
import yaml

from . import feeds

DBT = Path(os.environ.get("DBT_DIR") or Path(__file__).resolve().parents[2] / "dbt")
ORDER = [
    "bronze/brz_media_delivery", "bronze/brz_referrals", "bronze/brz_crm_accounts",
    "silver/slv_campaigns", "silver/slv_media", "silver/slv_referrals",
    "gold/gld_campaign_week", "gold/gld_channel_week",
]
GOLD = ["gld_campaign_week", "gld_channel_week"]
REF = re.compile(r"\{\{\s*(?:ref\('(\w+)'\)|source\('raw',\s*'(\w+)'\))\s*\}\}")


def schema() -> dict:
    return {m["name"]: m for m in yaml.safe_load((DBT / "models/schema.yml").read_text())["models"]}


def compile_sql(name: str) -> str:
    return REF.sub(lambda m: m.group(1) or m.group(2), (DBT / "models" / f"{name}.sql").read_text()).strip()


def test_sql(model: str, column: str, test) -> tuple[str, str]:
    """Same meaning as dbt's built-in generic tests: the query returns the failing rows."""
    if test == "not_null":
        return "not_null", f"select * from {model} where {column} is null"
    if test == "unique":
        return "unique", f"select {column} from {model} group by {column} having count(*) > 1"
    spec = test["relationships"]
    to = re.search(r"ref\('(\w+)'\)", spec["to"]).group(1)
    return "relationships", (f"select {column} from {model} where {column} is not null "
                             f"and {column} not in (select {spec['field']} from {to})")


class Warehouse:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.db = duckdb.connect()
            self.db.execute("create table media_delivery (week_start varchar, campaign_id varchar, channel varchar,"
                            " spend double, clicks integer, quarantined boolean)")
            self.db.execute("create table referrals (referral_id varchar, week_start varchar, campaign_id varchar,"
                            " referrals integer, quarantined boolean)")
            self.db.execute("create table crm_accounts (campaign_id varchar, client_name varchar,"
                            " service_line varchar, market varchar)")
            self.db.executemany("insert into crm_accounts values (?, ?, ?, ?)", feeds.CAMPAIGNS)
            self.weeks = 0
            self.blocked_columns: list[str] = []
            for _ in range(6):
                self._insert(*feeds.rows(self.weeks))
                self.weeks += 1
            self.run()

    def _insert(self, media, refs) -> None:
        self.db.executemany("insert into media_delivery values (?, ?, ?, ?, ?, ?)", media)
        self.db.executemany("insert into referrals values (?, ?, ?, ?, ?)", refs)

    def load_tonight(self) -> dict:
        with self.lock:
            if self.held:
                return self.status()
            media, refs, self.blocked_columns = feeds.tonight(self.weeks)
            self._insert(media, refs)
            self.weeks += 1
            return self.run()

    def quarantine(self) -> dict:
        with self.lock:
            self.db.execute("update media_delivery set quarantined = true where upper(trim(campaign_id)) not in"
                            " (select campaign_id from crm_accounts)")
            self.db.execute("""
                update referrals set quarantined = true where rowid in (
                    select rowid from referrals
                    qualify row_number() over (partition by referral_id order by rowid) > 1)""")
            return self.run()

    def run(self) -> dict:
        with self.lock:
            models = schema()
            results = []
            for path in ORDER:
                name = path.split("/")[1]
                sql = compile_sql(path)
                if name in GOLD:
                    self.db.execute(f"create or replace temp table next_{name} as {sql}")
                    continue
                kind = "view" if path.startswith("bronze") else "table"
                self.db.execute(f"create or replace {kind} {name} as {sql}")
                for col in models[name].get("columns", []):
                    for test in col.get("data_tests", []):
                        label, query = test_sql(name, col["name"], test)
                        failures = len(self.db.execute(query).fetchall())
                        results.append({"model": name, "column": col["name"], "test": label, "failures": failures})
            self.tests = results
            self.held = any(r["failures"] for r in results)
            if not self.held:
                for name in GOLD:
                    self.db.execute(f"create or replace table {name} as select * from next_{name}")
                self.published_week = feeds.week(self.weeks - 1)
                self.published_at = dt.datetime.now(dt.UTC).strftime("%H:%M UTC")
            return self.status()

    def status(self) -> dict:
        with self.lock:
            layers = [{"model": p.split("/")[1], "layer": p.split("/")[0],
                       "rows": self.db.execute(f"select count(*) from {p.split('/')[1]}").fetchone()[0]}
                      for p in ORDER]
            quarantined = [
                {"file": "media", "detail": f"Unknown campaign {c}, ${s:,.2f} spend"}
                for c, s in self.db.execute("select campaign_id, spend from media_delivery where quarantined").fetchall()
            ] + [
                {"file": "referrals", "detail": f"Duplicate referral row {r}"}
                for r, in self.db.execute("select referral_id from referrals where quarantined").fetchall()
            ]
            return {"held": self.held, "published_week": self.published_week, "published_at": self.published_at,
                    "loaded_week": feeds.week(self.weeks - 1), "tests": self.tests, "layers": layers,
                    "blocked_columns": self.blocked_columns, "quarantined": quarantined}

    def query(self, sql: str, params: list) -> tuple[list[str], list[list]]:
        with self.lock:
            cur = self.db.execute(sql, params)
            cols = [d[0] for d in cur.description]
            return cols, [[v if isinstance(v, (str, int, type(None))) else
                           v.isoformat() if isinstance(v, dt.date) else float(v) for v in r] for r in cur.fetchall()]
