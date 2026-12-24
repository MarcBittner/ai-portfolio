"""One lake table on disk: its Terraform definition, its Parquet files and what a query on it returns.

The reader follows the Athena rules for Parquet read by column name: a column the file does not have is NULL,
a narrower number is widened, any other difference in type is an error. That is written down here, not run on AWS.
"""
import functools
import hashlib
import json
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import hcl2

from . import sample

TYPES = {"string": "VARCHAR", "int": "INTEGER", "bigint": "BIGINT", "smallint": "SMALLINT", "tinyint": "TINYINT",
         "double": "DOUBLE", "float": "FLOAT", "boolean": "BOOLEAN", "timestamp": "TIMESTAMP", "date": "DATE"}
FROM_SQL = {v: k for k, v in TYPES.items()}
WIDER = {"tinyint": {"smallint", "int", "bigint"}, "smallint": {"int", "bigint"}, "int": {"bigint"},
         "float": {"double"}}
NAME = re.compile(r"[a-z_][a-z0-9_]{0,62}")
YOURS = "yours"


class LakeError(ValueError):
    """Something the person at the screen can act on."""


def readable(file_type: str, table_type: str) -> bool:
    return file_type == table_type or table_type in WIDER.get(file_type, ())


@functools.cache
def _database() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(config={"threads": 1, "memory_limit": "96MB", "autoinstall_known_extensions": False})


def connect() -> duckdb.DuckDBPyConnection:
    """A connection of its own on one shared engine; temporary tables stay private to it."""
    return _database().cursor()


@functools.lru_cache(maxsize=512)
def _footer(path: str, _mtime: int, _size: int) -> tuple[dict[str, str], int]:
    con = connect()
    try:
        rows = con.execute("DESCRIBE SELECT * FROM read_parquet(?, hive_partitioning = false)", [path]).fetchall()
        count = con.execute("SELECT count(*) FROM read_parquet(?)", [path]).fetchone()[0]
    finally:
        con.close()
    return {r[0]: FROM_SQL.get(r[1], r[1].lower()) for r in rows}, count


def footer(path: str) -> dict[str, str]:
    st = os.stat(path)
    return dict(_footer(str(path), st.st_mtime_ns, st.st_size)[0])


def rows_in(path: str) -> int:
    st = os.stat(path)
    return _footer(str(path), st.st_mtime_ns, st.st_size)[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True)
class Definition:
    name: str
    columns: tuple[tuple[str, str], ...]
    key: str
    freshness_hours: float

    def types(self) -> dict[str, str]:
        return dict(self.columns)


def _bare(value):
    return value.strip('"') if isinstance(value, str) else value


@functools.lru_cache(maxsize=64)
def parse_terraform(text: str) -> Definition:
    try:
        doc = hcl2.loads(text if text.endswith("\n") else text + "\n")
    except Exception as e:  # the grammar raises many types
        line = getattr(e, "line", None)
        raise LakeError(f"This is not valid Terraform{f', see line {line}' if line and line > 0 else ''}.") from e
    try:
        blocks = [body for r in doc.get("resource", []) for kind, named in r.items()
                  if _bare(kind) == "aws_glue_catalog_table" for body in named.values()]
        if len(blocks) != 1:
            raise LakeError("Expected exactly one aws_glue_catalog_table resource.")
        body = blocks[0]
        params = {_bare(k): _bare(v) for k, v in _one(body.get("parameters", {})).items()}
        columns = [(_bare(c["name"]), _bare(c["type"]).lower()) for c in _one(body["storage_descriptor"])["columns"]]
        name = _bare(body["name"])
        fresh = float(params.get("freshness_hours", 24))
    except LakeError:
        raise
    except (KeyError, TypeError, AttributeError, ValueError, IndexError) as e:
        raise LakeError("The table needs a name, a storage_descriptor with columns, and a number in "
                        "freshness_hours.") from e
    for n, t in columns:
        if not NAME.fullmatch(n) or n == "run":
            raise LakeError(f'"{n}" is not a column name this table can have.')
        if t not in TYPES:
            raise LakeError(f'Column {n} has type "{t}". This desk reads: {", ".join(TYPES)}.')
    if len({n for n, _ in columns}) != len(columns):
        raise LakeError("Two columns have the same name.")
    key = params.get("row_key", "")
    if key and key not in {n for n, _ in columns}:
        raise LakeError(f'row_key names "{key}", which is not a column of this table.')
    if not 0 < fresh <= 10_000:
        raise LakeError("freshness_hours must be above 0 and at most 10000.")
    return Definition(name, tuple(columns), key, fresh)


def _one(value):
    return value[0] if isinstance(value, list) else value


_BLOCK = re.compile(r'^[ \t]*columns\s*\{[^{}]*?\bname\s*=\s*"([^"]+)"[^{}]*\}[ \t]*\n?', re.MULTILINE)


def patch_terraform(text: str, rename: dict[str, str], retype: dict[str, str], drop: set[str],
                    add: list[tuple[str, str]]) -> str:
    """Edits only the column blocks concerned, so a review shows only what changed."""
    def edit(m):
        name, block = m[1], m[0]
        if name in drop:
            return ""
        if name in retype:
            block = re.sub(r'(\btype\s*=\s*")[^"]*', lambda t: t[1] + retype[name], block)
        if name in rename:
            block = re.sub(r'(\bname\s*=\s*")[^"]*', lambda t: t[1] + rename[name], block)
        return block
    text = _BLOCK.sub(edit, text)
    if add:
        last = None
        for last in _BLOCK.finditer(text):
            pass
        if last is None:
            raise LakeError("The table has no column left to add to.")
        text = text[:last.end()] + "".join(sample.COLUMN.format(n, t) + "\n" for n, t in add) + text[last.end():]
    return text


@functools.lru_cache(maxsize=256)
def columns_named(sql: str) -> tuple[frozenset[str], bool]:
    """The columns a query mentions, from DuckDB's own parser, and whether it says SELECT *."""
    con = connect()
    try:
        tree = json.loads(con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
    finally:
        con.close()
    found, star, todo = set(), False, [tree]
    while todo:
        node = todo.pop()
        if isinstance(node, dict):
            star |= node.get("class") == "STAR"
            if node.get("class") == "COLUMN_REF":
                found.add(node["column_names"][-1])
            todo.extend(node.values())
        elif isinstance(node, list):
            todo.extend(node)
    return frozenset(found), star


def _plain(v):
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="minutes")
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral() else float(v)
    return v if v is None or isinstance(v, (int, float, str, bool)) else str(v)


class Table:
    def __init__(self, root: Path, govcloud: Path, queries: dict[str, str]):
        self.root, self.govcloud, self.queries = root, govcloud, queries

    @classmethod
    def create(cls, root: Path, src: Path, govcloud: Path, queries: dict[str, str]) -> "Table":
        root.mkdir(parents=True)
        t = cls(root, govcloud, queries)
        t.write_tf((src / "table.tf").read_text())
        t.write_pointer({p.name.removeprefix("run="): [str(f) for f in sorted(p.glob("*.parquet"))]
                         for p in sorted(src.glob("run=*"))})
        return t

    @classmethod
    def from_sample(cls, work: Path, lake: Path, name: str) -> "Table":
        return cls.create(work / name, lake / name, lake / "govcloud" / f"{name}.parquet",
                          sample.TABLES[name]["queries"])

    def copy(self, to: Path) -> "Table":
        shutil.copytree(self.root, to)
        return Table(to, self.govcloud, self.queries)

    # Which files the readers see. The file is replaced in one step, so no reader meets half a change.
    def pointer(self) -> dict[str, list[str]]:
        raw = json.loads((self.root / "pointer.json").read_text())
        return {run: [str(self.root / p) for p in paths] for run, paths in raw.items()}

    def write_pointer(self, value: dict[str, list[str]]) -> None:
        inside = str(self.root) + os.sep
        self._replace("pointer.json", json.dumps(
            {run: [p.removeprefix(inside) for p in value[run]] for run in sorted(value)}))

    def _replace(self, name: str, text: str) -> None:
        part = self.root / f"{name}.part"
        part.write_text(text)
        os.replace(part, self.root / name)

    def tf(self) -> str:
        return (self.root / "table.tf").read_text()

    def write_tf(self, text: str) -> None:
        parse_terraform(text)
        self._replace("table.tf", text)

    def definition(self) -> Definition:
        return parse_terraform(self.tf())

    def _optional(self, name: str) -> str | None:
        path = self.root / name
        return path.read_text() if path.exists() else None

    def rule(self) -> str | None:
        return self._optional("landing_rule.yaml")

    def write_rule(self, text: str | None) -> None:
        if text is None:
            (self.root / "landing_rule.yaml").unlink(missing_ok=True)
        else:
            self._replace("landing_rule.yaml", text)

    def journal(self) -> dict | None:
        text = self._optional("journal.json")
        return json.loads(text) if text else None

    def write_journal(self, value: dict | None) -> None:
        if value is None:
            (self.root / "journal.json").unlink(missing_ok=True)
        else:
            self._replace("journal.json", json.dumps(value))

    def set_aside(self) -> list[dict]:
        return json.loads(self._optional("set_aside.json") or "[]")

    def write_set_aside(self, rows: list[dict]) -> None:
        self._replace("set_aside.json", json.dumps(rows))

    def hours_old(self) -> float:
        runs = self.pointer()
        if not runs:
            return float("inf")
        newest = datetime.strptime(max(runs)[:13], "%Y-%m-%d-%H")
        return (sample.NOW - newest).total_seconds() / 3600

    def drift(self) -> dict:
        """Compares each file's own footer with the Terraform definition."""
        want = self.definition().types()
        runs, kind = {}, "none"
        pointer = self.pointer()
        since: dict[str, str] = {}  # a column that was added later is not missing from the runs before it
        for run in sorted(pointer):
            for c in {c for p in pointer[run] for c in footer(p)}:
                since.setdefault(c, run)
        for run, paths in pointer.items():
            d = {"missing": set(), "clash": {}, "extra": {}}
            for p in paths:
                have = footer(p)
                d["missing"] |= {c for c in want.keys() - have.keys() if run >= since.get(c, "")}
                d["clash"] |= {c: t for c, t in have.items() if c in want and not readable(t, want[c])}
                d["extra"] |= {c: t for c, t in have.items() if c not in want}
            if any(d.values()):
                runs[run] = {k: sorted(v) for k, v in d.items()}
        for level, part in (("unseen", "extra"), ("loud", "clash"), ("silent", "missing")):
            if any(r[part] for r in runs.values()):
                kind = level
        broken = {c for r in runs.values() for c in r["missing"] + r["clash"]}
        want_run = {q: self.columns_read(sql) for q, sql in self.queries.items()}
        unknown = sorted(set().union(*want_run.values()) - want.keys() - {"run"} - self.aliases())
        if unknown and kind != "silent":
            kind = "loud"
        return {"kind": kind, "runs": runs, "unknown": unknown,
                "hit": [q for q, cols in want_run.items() if (broken | set(unknown)) & cols]}

    def aliases(self) -> set[str]:
        return {a.lower() for sql in self.queries.values() for a in re.findall(r"\bAS\s+(\w+)", sql, re.IGNORECASE)}

    def columns_read(self, sql: str) -> set[str]:
        named, star = columns_named(sql)
        return named | set(self.definition().types()) if star else set(named)

    def view(self, con, wanted: set[str]) -> None:
        """Creates the table the query will read, or raises the error a reader would meet."""
        d = self.definition()
        cols = [(n, t) for n, t in d.columns if n in wanted]
        parts = []
        for run, paths in self.pointer().items():
            for p in paths:
                have = footer(p)
                exprs = []
                for n, t in cols:
                    if n not in have:
                        exprs.append(f'CAST(NULL AS {TYPES[t]}) AS "{n}"')
                    elif readable(have[n], t):
                        exprs.append(f'CAST("{n}" AS {TYPES[t]}) AS "{n}"')
                    else:
                        raise LakeError(f"HIVE_BAD_DATA: column {n} is {have[n]} in run={run}/{Path(p).name} "
                                        f"but {t} in the table")
                exprs.append(f"'{run}' AS run")
                path = str(p).replace("'", "''")
                parts.append(f"SELECT {', '.join(exprs)} FROM read_parquet('{path}', hive_partitioning = false)")
        if not parts:
            empty = "".join(f'CAST(NULL AS {TYPES[t]}) AS "{n}", ' for n, t in cols)
            parts = [f"SELECT {empty}'' AS run WHERE false"]
        con.execute(f'CREATE OR REPLACE TEMP VIEW "{d.name}" AS ' + " UNION ALL ".join(parts))

    def rows(self, sql: str, limit: int = 100_000) -> tuple[list[str], list[list]]:
        con = connect()
        try:
            self.view(con, self.columns_read(sql))
            cur = con.execute(sql)
            return [c[0] for c in cur.description], [[_plain(v) for v in r] for r in cur.fetchmany(limit)]
        except duckdb.BinderException as e:
            m = re.search(r'column "?([\w.]+)"? not found', str(e))
            raise LakeError(f"COLUMN_NOT_FOUND: {m[1] if m else 'a column'} cannot be resolved") from e
        except duckdb.CatalogException as e:
            raise LakeError("TABLE_NOT_FOUND: the query names another table") from e
        finally:
            con.close()

    def query(self, name: str) -> dict:
        try:
            columns, rows = self.rows(self.queries[name])
            return {"columns": columns, "rows": rows}
        except LakeError as e:
            return {"error": str(e)}

    def land_rows(self, columns: list[tuple[str, str]], rows: list[tuple]) -> None:
        """Lands a visitor's batch as one more run, through the landing rule when the table has one."""
        from .repair import land
        con = connect()
        try:
            raw = self.root / YOURS / "raw.parquet"
            sample.write_parquet(con, raw, columns, rows)
        finally:
            con.close()
        run, path = f"{sample.run_id(sample.RUNS[-1])}-{YOURS}", raw
        aside = [r for r in self.set_aside() if r["run"] != run]
        if self.rule():
            path = self.root / YOURS / "landed.parquet"
            aside += land(raw, self.rule(), path, run)["set_aside"]
        self.write_set_aside(aside)
        self.write_pointer(self.pointer() | {run: [str(path)]})
