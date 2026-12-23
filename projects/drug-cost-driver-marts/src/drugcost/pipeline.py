"""The pipeline tasks. The page, the Airflow DAG and the tests call the same functions."""

import json
import re
from pathlib import Path

import duckdb

from . import data

DBT = Path(__file__).resolve().parents[2] / "dbt"
ORDER = [
    "staging/stg_drug_prices",
    "staging/stg_members",
    "marts/fct_claim_fills",
    "marts/mart_cost_drivers",
    "marts/mart_savings",
    "marts/mart_client_extract",
]
TASKS = ["land_files", "check_drug_file", "clean_drug_file", "check_clean_prices", "build_marts"]


def model_sql(name: str) -> str:
    """The models use no Jinja beyond ref() and source(), so the page can run the same files as dbt."""
    sql = (DBT / "models" / f"{name}.sql").read_text()
    sql = re.sub(r"\{\{\s*ref\('(\w+)'\)\s*\}\}", r"\1", sql)
    return re.sub(r"\{\{\s*source\('raw',\s*'(\w+)'\)\s*\}\}", r"\1", sql)


def schema() -> dict:
    return json.loads((DBT / "models" / "schema.yml").read_text())


def phi_tags(model: str) -> dict[str, str]:
    m = next(m for m in schema()["models"] if m["name"] == model)
    return {c["name"]: c["config"]["meta"]["phi"] for c in m["columns"]}


def _load(con, table: str, rows: list[dict]) -> None:
    cols = list(rows[0])
    types = ["DOUBLE" if isinstance(rows[0][c], float) else "BIGINT" if isinstance(rows[0][c], int) else "VARCHAR" for c in cols]
    con.execute(f"create or replace table {table} ({', '.join(f'{c} {t}' for c, t in zip(cols, types))})")
    # Column lists, not executemany: the latter takes seconds for this many rows.
    selects = ", ".join(f"unnest(?::{t}[]) as {c}" for c, t in zip(cols, types))
    con.execute(f"insert into {table} select {selects}", [[r[c] for r in rows] for c in cols])


def land_files(con) -> None:
    _load(con, "claims", data.claims())
    _load(con, "members", data.members())
    _load(con, "drug_file", data.drug_file())
    con.execute("create or replace table price_holds (ndc varchar, effective_date varchar, reason varchar)")


def _check(name, rule, failing, unit, examples):
    return {"check": name, "rule": rule, "failing": int(failing), "unit": unit, "passed": failing == 0, "examples": examples}


def check_drug_file(con, table: str = "drug_file") -> list[dict]:
    """The same three rules before and after cleaning."""
    q = lambda sql: con.execute(sql).fetchall()
    total = q("select count(*) from claims")[0][0]
    unmatched = q(f"select count(*) from claims c where not exists (select 1 from {table} p where p.ndc = c.ndc)")[0][0]
    bad_ndc = [r[0] for r in q(f"select distinct ndc from {table} where not regexp_full_match(ndc, '[0-9]{{11}}') order by 1 limit 3")]
    dups = q(f"select drug_name || ' from ' || effective_date, count(*) - 1 from {table} group by ndc, effective_date, drug_name having count(*) > 1 order by 1")
    jumps = q(
        f"""select ndc, drug_name, cast(effective_date as varchar), previous, price from (
              select ndc, drug_name, effective_date, unit_price as price,
                     lag(unit_price) over (partition by ndc order by effective_date) as previous
              from (select distinct ndc, drug_name, effective_date, unit_price from {table}))
            where previous is not null and price > previous * 5"""
    )
    return [
        _check("NDC joins to claims", "Every claim's 11 digit NDC is in the drug file", unmatched, f"of {total:,} claims unmatched", bad_ndc),
        _check("One row per NDC and date", "No repeated price rows", sum(d[1] for d in dups), "repeated rows", [d[0] for d in dups]),
        {
            **_check("Price change is plausible", "No unit price more than 5x the one before", len(jumps), "price jump",
                     [f"{j[1]}: ${j[3]:,.2f} to ${j[4]:,.2f} from {j[2]}" for j in jumps]),
            "holdable": [{"ndc": j[0], "effective_date": j[2], "drug_name": j[1]} for j in jumps],
        },
    ]


def clean_drug_file(con) -> None:
    con.execute(f"create or replace table stg_drug_prices as {model_sql(ORDER[0])}")


def build_marts(con) -> None:
    for name in ORDER[1:]:
        con.execute(f"create or replace table {name.split('/')[1]} as {model_sql(name)}")


class Run:
    def __init__(self) -> None:
        self.con = duckdb.connect()
        self.reset()

    def reset(self) -> None:
        for (name,) in self.con.execute("show tables").fetchall():
            self.con.execute(f"drop table {name}")
        land_files(self.con)
        self.log: list[dict] = []
        self.raw_checks: list[dict] = []
        self.clean_checks: list[dict] = []
        self.published = False

    def run(self) -> None:
        self.published = False
        self.raw_checks = check_drug_file(self.con)
        clean_drug_file(self.con)
        self.clean_checks = check_drug_file(self.con, "stg_drug_prices")
        blocked = [c["check"] for c in self.clean_checks if not c["passed"]]
        states = {
            "land_files": "ok",
            "check_drug_file": f"{sum(not c['passed'] for c in self.raw_checks)} rules fail on the file as received",
            "clean_drug_file": "ok",
            "check_clean_prices": "failed: " + ", ".join(blocked) if blocked else "ok",
            "build_marts": "not run" if blocked else "ok",
        }
        if not blocked:
            build_marts(self.con)
            self.published = True
        self.log = [{"task": t, "state": states[t]} for t in TASKS]

    def hold(self, ndc: str, effective_date: str, reason: str) -> None:
        open_rows = [h for c in self.clean_checks for h in c.get("holdable", [])]
        if not any(h["ndc"] == ndc and h["effective_date"] == effective_date for h in open_rows):
            raise ValueError("that price is not waiting for a decision")
        self.con.execute("insert into price_holds values (?, ?, ?)", [ndc, effective_date, reason])
        self.run()

    def rows(self, sql: str, params: list | None = None) -> list[dict]:
        cur = self.con.execute(sql, params or [])
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
