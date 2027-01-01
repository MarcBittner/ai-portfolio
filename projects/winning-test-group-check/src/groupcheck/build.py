"""Run once when the package is built: events, dbt, then the count over 200 made-up tests."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

from groupcheck.shape import CELLS, DAYS
from groupcheck.synth import prepared_events

SEED = 198
DBT = Path(__file__).parent / "dbt"


def data_dir():
    return Path(os.environ.get("DATA_DIR", "data"))


def run_pipeline(events, work):
    """Load raw events into DuckDB, run `dbt build`, return the daily counts and dbt's results."""
    import duckdb
    from dbt.cli.main import dbtRunner

    database = work / "events.duckdb"
    with duckdb.connect(str(database)) as con:
        con.register("incoming", events)
        con.execute("create table raw_events as select * from incoming")
    project = work / "dbt"
    shutil.copytree(DBT, project, dirs_exist_ok=True)
    os.environ["EVENTS_DB"] = str(database)
    result = dbtRunner().invoke(
        ["build", "--project-dir", str(project), "--profiles-dir", str(project),
         "--target-path", str(work / "target"), "--log-path", str(work / "logs"), "--quiet"]
    )
    if not result.success:
        raise RuntimeError(f"dbt build failed: {result.exception or 'a model or data test failed'}")
    tests = [
        {"name": r.node.name, "status": str(r.status), "failures": r.failures}
        for r in result.result.results
        if r.node.resource_type == "test"
    ]
    with duckdb.connect(str(database)) as con:
        rows = con.execute(
            "select version, day, phone, language, source, app_age, users, trials from counts_by_day"
        ).fetchall()
        seen = con.execute(
            "select count(*), count(distinct user_id) from raw_events where event = 'first_open'"
        ).fetchone()
    report = {
        "tests": sorted(tests, key=lambda t: t["name"]),
        "models": {p.stem: p.read_text() for p in sorted((DBT / "models").glob("*.sql"))},
        "first_openings": seen[0],
        "users": seen[1],
        "events": len(events["event"]),
    }
    return rows, report


def cell_counts(rows):
    """Sum all days: rows of (old users, old trials, new users, new trials) per cell."""
    index = {cell: i for i, cell in enumerate(CELLS)}
    counts = np.zeros((len(CELLS), 4), dtype=int)
    for version, _day, phone, language, source, age, users, trials in rows:
        at = 0 if version == "old" else 2
        counts[index[phone, language, source, age], at : at + 2] += (users, trials)
    return counts


def main():
    from groupcheck.count import count_all

    out = data_dir()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        rows, report = run_pipeline(prepared_events(SEED), Path(work))
    counts = cell_counts(rows)
    (out / "test.json").write_text(json.dumps({"days": DAYS, "counts": counts.tolist()}))
    (out / "dbt.json").write_text(json.dumps(report))
    (out / "count.json").write_text(json.dumps(count_all()))
    print(f"built {out}: {report['users']} users, {len(report['tests'])} data tests passed")


if __name__ == "__main__":
    sys.exit(main())
