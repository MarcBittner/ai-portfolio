"""Runs the dbt project in dbt/ on DuckDB: same SQL files and schema.yml tests, without the dbt process."""

import csv
import os
import re
import tempfile
from pathlib import Path

import duckdb
import jinja2
import yaml

from . import sample

ROOT = Path(os.environ.get("PROJECT_ROOT") or Path(__file__).resolve().parents[2])
DBT = ROOT / "dbt"


def lexicon_seed() -> list[dict]:
    with open(DBT / "seeds" / "event_lexicon.csv", newline="") as f:
        return list(csv.DictReader(f))


def models() -> dict[str, dict]:
    found = {}
    for path in sorted((DBT / "models").rglob("*.sql")):
        sql = path.read_text()
        found[path.stem] = {"name": path.stem, "layer": path.parent.name, "sql": sql,
                            "refs": re.findall(r"ref\('(\w+)'\)", sql),
                            "sources": re.findall(r"source\('raw',\s*'(\w+)'\)", sql)}
    return found


def docs() -> dict[str, dict]:
    out = {}
    for path in (DBT / "models").rglob("schema.yml"):
        for m in yaml.safe_load(path.read_text())["models"]:
            out[m["name"]] = m
    return out


def render(sql: str) -> str:
    return jinja2.Template(sql).render(ref=lambda n: n, source=lambda _, n: n)


def ordered(all_models: dict) -> list[str]:
    done: list[str] = []

    def visit(name):
        if name in done or name not in all_models:
            return
        for dep in all_models[name]["refs"]:
            visit(dep)
        done.append(name)

    for name in all_models:
        visit(name)
    return done


def load(con, table: str, rows: list[dict]) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="", delete=False) as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    try:
        con.execute(f"create or replace table {table} as select * from read_csv(?, header=true, all_varchar=false)",
                    [f.name])
    finally:
        os.unlink(f.name)


def build(release: int, lexicon: list[dict]):
    con = duckdb.connect()
    for name, rows in sample.tables(release).items():
        load(con, name, rows)
    load(con, "event_lexicon", lexicon)
    built = models()
    for name in ordered(built):
        con.execute(f"create table {name} as {render(built[name]['sql'])}")
    return con


def generic_sql(model: str, column: str, test: str) -> str:
    if test == "not_null":
        return f"select 1 from {model} where {column} is null"
    if test == "unique":
        return f"select {column} from {model} where {column} is not null group by 1 having count(*) > 1"
    raise ValueError(f"unsupported test: {test}")


def run_tests(con) -> list[dict]:
    checks = []
    for model, doc in sorted(docs().items()):
        for col in doc.get("columns", []):
            for t in col.get("data_tests", []):
                checks.append((f"{t} {model}.{col['name']}", generic_sql(model, col["name"], t)))
    for path in sorted((DBT / "tests").glob("*.sql")):
        checks.append((path.stem, render(path.read_text())))
    results = []
    for name, sql in checks:
        rows = con.execute(f"select count(*) from ({sql})").fetchone()[0]
        results.append({"test": name, "failing_rows": rows, "passed": rows == 0})
    return results


def rows(con, sql: str, params=None) -> list[dict]:
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]
