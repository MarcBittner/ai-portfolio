"""The same SQL on Spark gives the same answers as the engine the web app uses. Needs Java and pyspark."""

import shutil
from datetime import datetime, timedelta

import pytest

pytest.importorskip("pyspark")
if not shutil.which("java"):
    pytest.skip("Java is not installed", allow_module_level=True)

from tenantsales import footfall_stream
from tenantsales.engine import DuckEngine
from tenantsales.pipeline import SCENARIOS, Pipeline
from tenantsales.spark_job import SparkEngine, session


@pytest.fixture(scope="module")
def spark():
    s = session()
    yield s
    s.stop()


def rounded(rows):
    return [{k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()} for row in rows]


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_spark_matches_duckdb(spark, scenario):
    a, b = Pipeline(SparkEngine(spark)), Pipeline(DuckEngine())
    a.run(scenario)
    b.run(scenario)
    assert rounded(a.gold) == rounded(b.gold)
    assert [(r["store_id"], r["reason"]) for r in a.quarantine] == [(r["store_id"], r["reason"]) for r in b.quarantine]


def test_structured_stream_drops_duplicates(spark, tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    start = datetime(2026, 12, 22, 10)
    lines = [
        f'{{"event_id":"e{i}","mall_id":"CL-1","event_time":"{(start + timedelta(minutes=10 * i)).isoformat()}",'
        f'"visitors":5}}'
        for i in range(12)
    ]
    (source / "a.json").write_text("\n".join(lines + lines[:3]))
    (source / "b.json").write_text(
        '{"event_id":"x","mall_id":"CL-1","event_time":"2026-12-22T23:00:00","visitors":1}')
    footfall_stream.start(spark, str(source), str(tmp_path / "out"), str(tmp_path / "ck")).awaitTermination()
    totals = sorted(r["visitors"] for r in spark.read.parquet(str(tmp_path / "out")).collect())
    assert totals == [30, 30]
