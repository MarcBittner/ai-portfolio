"""Loads the records into DuckDB and runs dbt on them, for real, every time."""

import contextlib
import importlib.util
import os
import sys
import tempfile
import threading
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

# DuckDB looks for pandas at every bound value; absent, that is a disk search each time (a second a press).
if importlib.util.find_spec("pandas") is None:
    sys.modules["pandas"] = None

PROJECT = str(Path(__file__).parent / "dbt")
WORK = Path(tempfile.mkdtemp(prefix="held-reading-"))
DB = WORK / "warehouse.duckdb"
FLAGS = [
    "--project-dir", PROJECT, "--profiles-dir", PROJECT, "--target-path", str(WORK / "target"),
    "--log-path", str(WORK / "logs"), "--log-level", "none", "--log-level-file", "none",
    "--no-send-anonymous-usage-stats", "--no-version-check", "--no-write-json", "--no-partial-parse",
]  # fmt: skip

TABLES = {
    "raw_practice": "patient varchar, number varchar, version integer, status varchar, day date, setting varchar, "
    "systolic double, diastolic double, unit varchar",
    "raw_occasion": "patient varchar, source varchar, number varchar, version integer, used boolean, held boolean",
    "raw_patients": "patient varchar, birth_date date, has_high_blood_pressure boolean",
}
TABLES["raw_outside"] = TABLES["raw_home"] = TABLES["raw_practice"]

_lock = threading.Lock()  # dbt is not safe to run twice at once in one process
_manifest = None


class ChecksFailed(Exception):
    def __init__(self, failed: list[str]):
        super().__init__(", ".join(failed) or "dbt could not run")
        self.failed = failed


def _parse():
    global _manifest
    if _manifest is None:
        os.environ["HELD_READING_DB"] = str(DB)
        result = dbtRunner().invoke(["parse", *FLAGS])
        if not result.success:
            raise ChecksFailed([str(result.exception)])
        _manifest = result.result
    return _manifest


def run(rows: dict[str, list[tuple]]) -> dict:
    """Builds the models and returns the quality model's rows and the SQL that ran."""
    with _lock:
        manifest = _parse()
        os.environ["HELD_READING_DB"] = str(DB)
        with contextlib.closing(duckdb.connect(str(DB))) as con:
            for name, columns in TABLES.items():
                con.execute(f"create or replace table {name} ({columns})")
                if rows[name]:
                    # one statement: row by row DuckDB takes seconds for a thousand rows
                    one = "(" + ", ".join("?" * len(rows[name][0])) + ")"
                    many = ", ".join([one] * len(rows[name]))
                    con.execute(f"insert into {name} values {many}", [v for row in rows[name] for v in row])
        result = dbtRunner(manifest=manifest).invoke(["build", *FLAGS])
        if not result.success:
            bad = [r.node.name for r in result.result or [] if r.status in ("error", "fail")]
            raise ChecksFailed(bad)
        sql = next(r.node.compiled_code for r in result.result if r.node.name == "bp_control")
        tests = sum(r.node.resource_type == "test" for r in result.result)
        with contextlib.closing(duckdb.connect(str(DB))) as con:
            found = con.execute("select patient, reading_day, systolic, diastolic, result from bp_control").fetchall()
        control = {p: {"day": d, "systolic": s, "diastolic": di, "result": res} for p, d, s, di, res in found}
        return {"control": control, "sql": sql.strip(), "tests": tests}
