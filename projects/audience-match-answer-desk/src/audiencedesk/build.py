"""Build both warehouse states with dbt: after the first load, then after the second on top of it."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb

from . import seed

WAREHOUSE = Path(__file__).parent / "warehouse"


def land(db: Path, batch: dict) -> None:
    con = duckdb.connect(str(db))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for table, columns in seed.TABLES.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS raw.{table} ({columns})")
        rows = batch[table]
        if rows:
            marks = ",".join("?" * len(rows[0]))
            con.executemany(f"INSERT INTO raw.{table} VALUES ({marks})", rows)
    con.close()


def dbt_build(db: Path, work: Path) -> list[dict]:
    env = {**os.environ, "DESK_DB": str(db), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
    done = subprocess.run(
        [sys.executable, "-m", "dbt.cli.main", "build", "--project-dir", str(WAREHOUSE),
         "--profiles-dir", str(WAREHOUSE), "--target-path", str(work), "--log-path", str(work)],
        env=env, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stdout[-4000:] + done.stderr[-2000:])
    manifest = json.loads((work / "manifest.json").read_text())["nodes"]
    checks = []
    for r in json.loads((work / "run_results.json").read_text())["results"]:
        node = manifest[r["unique_id"]]
        if node["resource_type"] == "test":
            checks.append({"name": node["name"], "status": r["status"], "rows": r.get("failures") or 0,
                           "about": node.get("description") or node["config"].get("meta", {}).get("about", "")})
    return sorted(checks, key=lambda c: (c["status"] == "pass", c["name"]))


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    one, two = seed.batches()
    with tempfile.TemporaryDirectory() as tmp:
        first, second = out / "load1.duckdb", out / "load2.duckdb"
        first.unlink(missing_ok=True)
        land(first, one)
        (out / "checks1.json").write_text(json.dumps(dbt_build(first, Path(tmp) / "a")))
        shutil.copyfile(first, second)
        land(second, two)
        (out / "checks2.json").write_text(json.dumps(dbt_build(second, Path(tmp) / "b")))


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "build"))
