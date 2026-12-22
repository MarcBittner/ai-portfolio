"""The PySpark job must give the same rows as the SQLite path the web app uses."""

import shutil
import sys
from pathlib import Path

import pytest

from provider_survivorship import engine
from provider_survivorship.data import DEFAULT_RULES, LOADS, deliveries

pyspark = pytest.importorskip("pyspark")
if not shutil.which("java"):
    pytest.skip("no Java runtime", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "databricks"))


@pytest.fixture(scope="module")
def spark():
    session = (pyspark.sql.SparkSession.builder.master("local[1]").appName("survivorship")
               .config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "1")
               .config("spark.driver.bindAddress", "127.0.0.1").config("spark.driver.host", "127.0.0.1").getOrCreate())
    yield session
    session.stop()


def test_spark_matches_sqlite(spark):
    import survivorship_job

    expected = engine.run(LOADS[-1])
    bronze = deliveries()
    held = [(f["file"],) for f in expected["quality"] if f["status"] == "quarantined"]
    spark.createDataFrame([tuple(r[c] for c in engine.BRONZE_COLUMNS) for r in bronze], engine.BRONZE_COLUMNS
                          ).createOrReplaceTempView("bronze")
    spark.createDataFrame(held, ["file_name"]).createOrReplaceTempView("quarantine")
    spark.createDataFrame(engine.rule_rows(DEFAULT_RULES), ["field", "source", "priority", "max_age_days"]
                          ).createOrReplaceTempView("rules")
    candidates, history = survivorship_job.build(spark, LOADS[-1])

    def winners(rows):
        return sorted((r["npi"], r["field"], r["value"], r["source"]) for r in rows
                      if r["as_of"] == LOADS[-1] and r["place"] == 1)

    def versions(rows):
        return sorted((r["npi"], r["field"], r["value"], r["source"], r["valid_from"], r["valid_to"] or 0) for r in rows)

    assert winners(candidates.collect()) == winners(expected["candidates"])
    assert versions(history.collect()) == versions(expected["history"])
