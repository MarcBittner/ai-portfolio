"""Make everything the app reads: the made-up raw files, the Spark tables, the Delta versions.

    python -m gaugetrace.build data
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from deltalake import DeltaTable, write_deltalake

from gaugetrace import app_data, plant, score, spark_job


def delta(folder: Path, table: pa.Table) -> None:
    write_deltalake(str(folder), table, mode="overwrite", schema_mode="overwrite")


def build(out: Path, raw: Path | None = None) -> None:
    shutil.rmtree(out, ignore_errors=True)
    (out / "parquet").mkdir(parents=True)
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        raw = raw or work / "raw"
        plant.generate(raw)
        spark_job.run(raw, work / "spark")
        tables = {}
        for layer in ("raw", "cleaned", "ready"):
            for folder in sorted((work / "spark" / layer).iterdir()):
                tables[layer, folder.name] = pq.read_table(folder)
                delta(out / "delta" / layer / folder.name, tables[layer, folder.name])

    # The doubt is a new version of the cleaned readings. Version 0 stays as it was.
    readings = tables["cleaned", "readings"]
    path = out / "delta" / "cleaned" / "readings"
    for name, table in tables.items():
        if name[0] != "raw":
            pq.write_table(table, out / "parquet" / f"{name[1]}.parquet", compression="zstd")
    delta(path, readings.append_column("doubted", doubted_tests(out / "parquet", readings)))
    pq.write_table(DeltaTable(str(path), version=0).to_pyarrow_table(engine="datafusion"),
                   out / "parquet" / "readings_as_sent.parquet", compression="zstd")
    pq.write_table(DeltaTable(str(path)).to_pyarrow_table(engine="datafusion"), out / "parquet" / "readings.parquet",
                   compression="zstd")

    con = app_data.connect(out)
    as_sent = app_data.reports(con, "readings_as_sent", doubted=[])
    delta(out / "delta" / "ready" / "reports_sent", pa.Table.from_pylist([as_sent]))
    (out / "facts.json").write_text(json.dumps({"reports_sent": as_sent, "practice": score.run()}))


def doubted_tests(parquet: Path, readings: pa.Table) -> pa.Array:
    """Which readings were taken on the doubted gauge since its last good calibration: by gauge and time."""
    con = duckdb.connect()
    log = str(parquet / "gauge_log.parquet").replace("'", "''")
    ids = con.sql(
        f"select distinct r.test_id from readings r join read_parquet('{log}') g "
        "on g.stand = r.stand and r.tested_utc >= g.from_utc and r.tested_utc < g.to_utc "
        "where g.gauge = $gauge and r.tested_utc >= $since",
        params={"gauge": plant.SUSPECT, "since": plant.LAST_GOOD}).to_arrow_table()
    return pc.is_in(readings["test_id"], value_set=ids["test_id"].combine_chunks())


if __name__ == "__main__":
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "data"))
