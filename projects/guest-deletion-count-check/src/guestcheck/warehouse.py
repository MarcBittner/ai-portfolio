"""One private copy of the warehouse in DuckDB, built by running the SQL of the dbt models."""
import csv
import hashlib
import re
import secrets
import tempfile
import threading
from functools import cache
from pathlib import Path
from xml.etree import ElementTree

import duckdb
import yaml

from . import world

ROOT = Path(__file__).resolve().parents[2]
DBT = ROOT / "dbt"
TDS = ROOT / "tableau" / "guest_sales.tds"
LIST_KEY = secrets.token_hex(16)
LAYERS = ("bronze", "silver", "gold")
MODEL_ORDER = ("bronze_ticket_lines", "silver_ticket_sales", "silver_guests", "gold_tickets_sold",
               "gold_returning_guests", "gold_guest_sales")

TYPES = {"tickets": "integer", "bought_at": "timestamp", "show_day": "date", "requested_on": "date",
         "look_again": "date", "written_on": "date"}


def _models():
    found = {p.stem: (layer, p.read_text()) for layer in LAYERS for p in (DBT / "models" / layer).glob("*.sql")}
    return {name: found[name] for name in MODEL_ORDER}


def render(sql, key=LIST_KEY, incremental=False, this=""):
    """The few dbt tags these models use. Anything else is an error, so the app cannot drift from dbt."""
    sql = re.sub(r"\{#.*?#\}", "", sql, flags=re.DOTALL)
    sql = re.sub(r"\{% if is_incremental\(\) %\}(.*?)\{% endif %\}", lambda m: m[1] if incremental else "", sql,
                 flags=re.DOTALL)
    sql = re.sub(r"\{\{ source\('(\w+)', '(\w+)'\) \}\}", r"\1.\2", sql)
    sql = re.sub(r"\{\{ ref\('(\w+)'\) \}\}", lambda m: f"{_models()[m[1]][0]}.{m[1]}", sql)
    sql = sql.replace("{{ this }}", this).replace('{{ var("list_key") }}', key)
    if "{{" in sql or "{%" in sql:
        raise ValueError("unsupported dbt tag")
    return "\n".join(line for line in sql.splitlines() if line.strip())


def door_sql(key=LIST_KEY):
    text = (DBT / "macros" / "stop_at_the_door.sql").read_text()
    text = re.sub(r"\{#.*?#\}", "", text, flags=re.DOTALL)
    return render(re.search(r"\{% macro stop_at_the_door\(\) %\}(.*?)\{% endmacro %\}", text, re.DOTALL)[1], key)


def extract_columns():
    return [c.get("name").strip("[]") for c in ElementTree.parse(TDS).getroot().findall("column")]


@cache
def sources():
    """(schema, table) -> column names, as sources.yml declares them."""
    doc = yaml.safe_load((DBT / "models" / "sources.yml").read_text())
    return {(s["name"], t["name"]): [c["name"] for c in t["columns"]] for s in doc["sources"] for t in s["tables"]}


def create_sources(con, rows):
    """Creates every source table. `rows` maps (schema, table) to a list of dicts."""
    for (schema, table), columns in sources().items():
        data = rows.get((schema, table), [])
        # A column somebody added without telling the catalog.
        if table == "show_followups":
            columns = columns + ["contact_email"]
        spec = ", ".join(f"{c} {TYPES.get(c, 'varchar')}" for c in columns)
        con.execute(f"create schema if not exists {schema}")
        con.execute(f"create table {schema}.{table} ({spec})")
        if data:
            with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as f:
                writer = csv.DictWriter(f, columns)
                writer.writeheader()
                writer.writerows(data)
                f.flush()
                con.execute(f"copy {schema}.{table} from '{f.name}' (header, nullstr '')")


def seed_rows():
    return {("landing", "ticket_shop_file"): world.lines(), ("landing", "shows"): world.shows(),
            ("service", "guest_notes"): world.notes(), ("reporting", "show_followups"): world.followups()}


class Warehouse:
    def __init__(self, path, log=None):
        self.con = duckdb.connect(str(path), config={"threads": 1, "memory_limit": "96MB"})
        self.log = [] if log is None else log

    def run(self, sql, params=()):
        self.log.append(sql.replace(LIST_KEY, "<key>"))
        return self.con.execute(sql, list(params))

    def rows(self, sql, params=()):
        return self.con.execute(sql, list(params)).fetchall()

    def records(self, sql, params=()):
        cursor = self.con.execute(sql, list(params))
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]

    def build(self, name):
        layer, sql = _models()[name]
        target = f"{layer}.{name}"
        exists = self.rows("select 1 from information_schema.tables where table_schema = ? and table_name = ?",
                           (layer, name))
        if layer == "bronze" and exists:
            self.run(f"insert into {target}\n{render(sql, incremental=True, this=target)}")
        else:
            self.run(f"create schema if not exists {layer}")
            self.run(f"create or replace table {target} as\n{render(sql)}")

    def rebuild(self, include_bronze=False):
        for name in MODEL_ORDER:
            if include_bronze or not name.startswith("bronze"):
                self.build(name)

    def refresh_extract(self, full):
        columns = ", ".join(extract_columns())
        if full:
            self.run("create schema if not exists extract")
            self.run(f"create or replace table extract.guest_sales as select {columns} from gold.gold_guest_sales")
        else:
            self.run(f"insert into extract.guest_sales select {columns} from gold.gold_guest_sales "
                     "where row_key not in (select row_key from extract.guest_sales)")

    def nightly_load(self, door=True):
        """Returns the number of lines stopped at the door."""
        stopped = self.run(door_sql()).fetchone()[0] if door else 0
        self.rebuild(include_bronze=True)
        return stopped


_lock = threading.Lock()
_base = None


def base_path():
    """The warehouse as it stands on the morning of the request. Built once, never written again."""
    global _base
    with _lock:
        if _base is None:
            folder = Path(tempfile.mkdtemp(prefix="guestcheck-"))
            wh = Warehouse(folder / "base.duckdb")
            create_sources(wh.con, seed_rows())
            wh.nightly_load()
            wh.refresh_extract(full=True)
            wh.con.close()
            _base = folder / "base.duckdb"
    return _base


class Copy(Warehouse):
    """A fresh copy in memory for one press. The morning's warehouse is only read."""

    def __init__(self):
        super().__init__(":memory:")
        self.con.execute(f"attach '{base_path()}' as base (read_only)")
        self.con.execute("copy from database base to memory")
        self.con.execute("detach base")


def code_for(email):
    return "g-" + hashlib.sha256(email.strip().lower().encode()).hexdigest()[:12]
