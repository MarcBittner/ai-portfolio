"""Runs the dbt model and test files in DuckDB. Only ref(), source() and a test severity are used in them."""
import re
from datetime import date, datetime
from graphlib import TopologicalSorter
from pathlib import Path

import duckdb
import yaml

from .data import raw_tables

ROOT = Path(__file__).parent / "warehouse"
REF = re.compile(r"\{\{\s*ref\('(\w+)'\)\s*\}\}")
SOURCE = re.compile(r"\{\{\s*source\('raw',\s*'(\w+)'\)\s*\}\}")
CONFIG = re.compile(r"\{\{\s*config\(severity='(\w+)'\)\s*\}\}")


def compile_sql(sql):
    return SOURCE.sub(r"raw.\1", REF.sub(r"\1", CONFIG.sub("", sql))).strip()


def models():
    files = {p.stem: p.read_text() for p in ROOT.glob("models/*/*.sql")}
    order = TopologicalSorter({name: REF.findall(sql) for name, sql in files.items()}).static_order()
    return [(name, files[name]) for name in order]


def load_raw(con, load="clean", decisions=()):
    con.execute("create schema if not exists raw")
    for name, (columns, rows) in raw_tables(load, decisions).items():
        con.execute(f"create or replace table raw.{name} ({columns})")
        if rows:
            con.executemany(f"insert into raw.{name} values ({', '.join('?' * len(rows[0]))})", rows)


def rows(con, sql):
    cursor = con.execute(sql)
    names = [c[0] for c in cursor.description]
    plain = lambda v: v.isoformat() if isinstance(v, (date, datetime)) else v
    return [{n: plain(v) for n, v in zip(names, row)} for row in cursor.fetchall()]


def build(load="clean", decisions=()):
    con = duckdb.connect(config={"threads": 1, "memory_limit": "128MB"})
    try:
        load_raw(con, load, decisions)
        for name, sql in models():
            con.execute(f"create table {name} as {compile_sql(sql)}")
        tests = []
        for path in sorted(ROOT.glob("tests/*.sql")):
            text = path.read_text()
            severity = CONFIG.search(text)
            failing = rows(con, compile_sql(text))
            tests.append({
                "name": path.stem,
                "severity": severity.group(1) if severity else "error",
                "failures": len(failing),
                "sample": failing[:3],
                "sql": text.strip(),
            })
        return {
            "tests": tests,
            "tieout": rows(con, "select * from arr_tieout")[0],
            "practices": rows(con, "select * from customer360 order by (attention = ''), arr desc, name"),
            "differences": rows(con, "select * from arr_differences order by abs(difference) desc, name"),
            "records": rows(con, "select * from int_identity_map order by source, source_key"),
        }
    finally:
        con.close()


def definitions():
    spec = yaml.safe_load((ROOT / "models" / "schema.yml").read_text())
    out = []
    for model in spec["models"]:
        for column in model.get("columns", []):
            term, _, meaning = column["description"].partition(": ")
            out.append({"term": term, "meaning": meaning, "column": f"{model['name']}.{column['name']}"})
    return out
