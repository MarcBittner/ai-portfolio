import os
import sys

import pytest

from roadfeed import data, pipeline

pyspark = pytest.importorskip("pyspark")
jdk4py = pytest.importorskip("jdk4py")

FIXES = {"phone-08": "local_time", "car-07": "kmh", "fleet-09": "dedupe", "car-09": "accept_gap"}


@pytest.fixture(scope="module")
def spark():
    os.environ["JAVA_HOME"] = str(jdk4py.JAVA_HOME)
    os.environ["PYSPARK_PYTHON"] = sys.executable
    session = (
        pyspark.sql.SparkSession.builder.master("local[2]")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.driver.memory", "1g")
        .getOrCreate()
    )
    yield session
    session.stop()


@pytest.mark.parametrize("fixes", [FIXES, {}])
def test_spark_job_matches_the_app(spark, tmp_path, fixes):
    from roadfeed import spark_job

    raw = data.raw_pings()
    expected = pipeline.run(raw, fixes)
    held = [b["id"] for b in expected["batches"] if b["status"] == "held"]
    raw.to_parquet(tmp_path / "raw.parquet", index=False)
    spark_job.main(spark, str(tmp_path / "raw.parquet"), str(tmp_path / "out"), fixes, held)
    got = {(r.segment_id, r.slot): (round(r.mph, 1), r.vehicles)
           for r in spark.read.parquet(str(tmp_path / "out")).collect()}
    want = {(c["segment_id"], c["slot"]): (c["mph"], c["vehicles"])
            for c in expected["cells"] if c["state"] == "measured"}
    assert got.keys() == want.keys()
    for key, (mph, vehicles) in want.items():
        assert got[key][1] == vehicles
        assert got[key][0] == pytest.approx(mph, abs=0.11)
