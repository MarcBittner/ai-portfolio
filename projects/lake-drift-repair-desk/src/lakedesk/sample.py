"""Writes the invented lake: Parquet files, one Terraform file per table and the queries that read them."""
import random
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

NOW = datetime(2027, 3, 2, 18, 40)
RUNS = [datetime(2027, 3, 1) + timedelta(hours=6 * i) for i in range(8)]
REGIONS = ["Coastal", "Highland", "Lake", "Plains"]
COUNTIES = ["Alder", "Birch", "Cedar", "Dogwood", "Elm"]


def run_id(at: datetime) -> str:
    return at.strftime("%Y-%m-%d-%H")


TERRAFORM = Path(__file__).parent / "tables"
COLUMN = '    columns {{\n      name = "{}"\n      type = "{}"\n    }}'

TABLES = {
    "hospital_beds": {
        "title": "Open hospital beds",
        "columns": [("hospital_id", "string"), ("region", "string"), ("reported_at", "timestamp"),
                    ("beds_available", "int"), ("icu_available", "int")],
        "queries": {
            "Hospitals to divert ambulances from (under 5 open beds)":
                "SELECT hospital_id, region, beds_available\nFROM hospital_beds\n"
                "WHERE run = (SELECT MAX(run) FROM hospital_beds)\n  AND beds_available < 5\nORDER BY hospital_id",
            "Open beds by region":
                "SELECT region, SUM(beds_available) AS open_beds\nFROM hospital_beds\n"
                "WHERE run = (SELECT MAX(run) FROM hospital_beds)\nGROUP BY region\nORDER BY region",
        },
    },
    "resource_requests": {
        "title": "Requests for supplies and crews",
        "columns": [("request_id", "int"), ("county", "string"), ("item", "string"), ("quantity", "int")],
        "queries": {
            "Requests by county, all runs":
                "SELECT county, COUNT(request_id) AS requests, SUM(quantity) AS units\nFROM resource_requests\n"
                "GROUP BY county\nORDER BY county",
        },
    },
    "shelter_checkins": {
        "title": "People checked in at shelters",
        "columns": [("shelter_id", "string"), ("county", "string"), ("people", "int")],
        "queries": {
            "People in shelters by county":
                "SELECT county, SUM(people) AS people\nFROM shelter_checkins\n"
                "WHERE run = (SELECT MAX(run) FROM shelter_checkins)\nGROUP BY county\nORDER BY county",
        },
    },
    "road_closures": {
        "title": "Closed roads",
        "columns": [("road_id", "string"), ("county", "string"), ("closed", "boolean")],
        "queries": {
            "Closed roads by county":
                "SELECT county, COUNT(*) AS closed_roads\nFROM road_closures\n"
                "WHERE closed AND run = (SELECT MAX(run) FROM road_closures)\nGROUP BY county\nORDER BY county",
        },
    },
}


def write_parquet(con: duckdb.DuckDBPyConnection, path: Path, columns: list[tuple[str, str]], rows: list[tuple]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sql_type = {"string": "VARCHAR"}
    ddl = ", ".join(f'"{n}" {sql_type.get(t, t.upper())}' for n, t in columns)
    con.execute(f"CREATE OR REPLACE TEMP TABLE out ({ddl})")
    if rows:
        con.executemany(f"INSERT INTO out VALUES ({', '.join('?' * len(columns))})", rows)
    con.execute(f"COPY out TO '{path}' (FORMAT parquet)")
    con.execute("DROP TABLE out")


def _beds(rng, base, at, new):
    rows = []
    for i, (staffed, extra) in enumerate(base):
        beds = max(0, staffed + rng.randint(-2, 2))
        row = (f"H{i + 1:02d}", REGIONS[i // 10], at - timedelta(minutes=rng.randint(5, 50)))
        icu = max(0, beds // 5 + rng.randint(-1, 1))
        rows.append(row + ((beds, beds + extra, icu) if new else (beds, icu)))
    columns = list(TABLES["hospital_beds"]["columns"])
    if new:
        columns[3:4] = [("beds_available_staffed", "int"), ("beds_available_licensed", "int")]
    return columns, rows


def _requests(rng, at_index, new, start):
    items = ["Water pallet", "Generator", "Cots", "Sandbags", "Road crew"]
    columns = list(TABLES["resource_requests"]["columns"])
    if new:
        columns[0] = ("request_id", "bigint")
    first = start + at_index * 24
    return columns, [(first + i, rng.choice(COUNTIES), rng.choice(items), rng.randint(1, 40)) for i in range(24)]


def _shelters(rng, new):
    columns = list(TABLES["shelter_checkins"]["columns"])
    if new:
        columns.append(("pets", "int"))
    return columns, [(f"S{i + 1:02d}", COUNTIES[i % 5], rng.randint(20, 180)) + ((rng.randint(0, 25),) if new else ())
                     for i in range(20)]


def _roads(rng):
    return TABLES["road_closures"]["columns"], [
        (f"R{i + 1:02d}", COUNTIES[i % 5], rng.random() < 0.4) for i in range(30)]


def build(root: Path) -> None:
    """root/<table>/{table.tf, run=<id>/part-<n>.parquet} and root/govcloud/<table>.parquet."""
    con = duckdb.connect(config={"threads": 1, "memory_limit": "64MB"})
    rng = random.Random(41)
    base = [(rng.choice([2, 3, 6, 9, 14, 18, 22, 27, 31, 38]), rng.randint(8, 30)) for _ in range(40)]
    # Request numbers pass 2,147,483,647, the largest a 32-bit int holds, inside the last run.
    start = 2_147_483_647 - 7 * 24 - 4

    def rows_for(table, i, at, new):
        if table == "hospital_beds":
            return _beds(rng, base, at, new)
        if table == "resource_requests":
            return _requests(rng, i, new, start)
        return _shelters(rng, new) if table == "shelter_checkins" else _roads(rng)

    new_from = {"hospital_beds": 6, "resource_requests": 7, "shelter_checkins": 7, "road_closures": 99}
    for table in TABLES:
        folder = root / table
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TERRAFORM / f"{table}.tf", folder / "table.tf")
        for i, at in enumerate(RUNS[:7] if table == "road_closures" else RUNS):
            columns, rows = rows_for(table, i, at, i >= new_from[table])
            half = len(rows) // 2
            for part, chunk in enumerate((rows[:half], rows[half:])):
                write_parquet(con, folder / f"run={run_id(at)}" / f"part-{part}.parquet", columns, chunk)
        # GovCloud gets each product release weeks later, so its files still have the old shape.
        columns, rows = rows_for(table, 3, RUNS[7], False)
        write_parquet(con, root / "govcloud" / f"{table}.parquet", columns, rows)
    con.close()
