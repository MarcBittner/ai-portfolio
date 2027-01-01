"""The tables the app reads, as DuckDB views over the Parquet exports."""

from pathlib import Path

import duckdb

REPORTS_SQL = (Path(__file__).parent / "reports.sql").read_text()


def connect(data: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(config={"memory_limit": "48MB", "threads": 1})
    for file in sorted((data / "parquet").glob("*.parquet")):
        path = str(file).replace("'", "''")
        con.execute(f"create view {file.stem} as select * from read_parquet('{path}')")
    return con


def reports(con, readings: str, doubted: list[tuple[str, int]]) -> dict:
    cur = con.cursor()
    cur.execute("create temp table doubted(serial varchar, life int)")
    if doubted:
        cur.execute("insert into doubted select unnest(?), unnest(?)",
                    [[s for s, _ in doubted], [n for _, n in doubted]])
    row = cur.execute(REPORTS_SQL.format(readings=readings)).fetchone()
    cur.close()
    return dict(zip(("passed_first", "instruments", "on_time", "deliveries"), row, strict=True))
