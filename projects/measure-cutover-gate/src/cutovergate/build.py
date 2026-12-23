"""Run the legacy job and a real `dbt build` for every combination of fixes, and save what each produced."""

import itertools
import json
import os
import sys
import tempfile
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from cutovergate import data

PROJECT = Path(os.environ.get("DBT_DIR") or Path(__file__).resolve().parents[2] / "dbt")


def key(match_by_person: bool, include_type_1: bool) -> str:
    return f"{int(match_by_person)}{int(include_type_1)}"


def _dbt(command: str, flags: dict, work: str):
    result = dbtRunner().invoke(
        [command, "--project-dir", str(PROJECT), "--profiles-dir", str(PROJECT), "--vars", json.dumps(flags),
         "--target-path", f"{work}/target", "--log-path", f"{work}/logs", "--quiet", "--no-send-anonymous-usage-stats"]
    )
    if result.exception:
        raise result.exception
    return result.result


def _variant(match_by_person: bool, include_type_1: bool, work: str) -> dict:
    db_path = f"{work}/{key(match_by_person, include_type_1)}.duckdb"
    data.load(db_path)
    os.environ["CUTOVER_DB"] = db_path
    flags = {"match_by_person": match_by_person, "include_type_1": include_type_1}
    models = _dbt("run", flags, work)
    failed = [r.node.name for r in models if r.status != "success"]
    if failed:
        raise RuntimeError(f"dbt models failed: {failed}")
    checks = [
        {"name": r.node.name, "passed": r.status == "pass", "failing_rows": int(r.failures or 0)}
        for r in _dbt("test", flags, work)
    ]
    with duckdb.connect(db_path) as db:
        rows = db.execute("select measure, person_id, met from main.fct_measure_member order by 1, 2").fetchall()
    return {"rows": rows, "checks": sorted(checks, key=lambda c: c["name"])}


def build() -> dict:
    with tempfile.TemporaryDirectory() as work:
        legacy_db = f"{work}/legacy.duckdb"
        data.load(legacy_db)
        sql = (Path(__file__).parent / "legacy.sql").read_text()
        with duckdb.connect(legacy_db) as db:
            legacy = db.execute(sql).fetchall()
            reversed_claims = db.execute(
                "select m.person_id, c.claim_id from raw.claims c join raw.members m using (source_id) "
                "where c.status = 'reversed' order by 1, 2"
            ).fetchall()
        variants = {key(a, b): _variant(a, b, work) for a, b in itertools.product((False, True), repeat=2)}
    return {"legacy": legacy, "variants": variants, "reversed_claims": dict(reversed_claims)}


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "results.json")
    out.write_text(json.dumps(build(), default=str))
