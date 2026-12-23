"""The PySpark job returns the rows the SQL models return."""

import shutil

import pytest

from drugcost import data, pipeline

pyspark = pytest.importorskip("pyspark")
if not shutil.which("java"):
    pytest.skip("needs Java", allow_module_level=True)

from jobs.spark_clean import clean_prices, price_fills


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession

    s = SparkSession.builder.master("local[2]").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", "4").getOrCreate()
    yield s
    s.stop()


def test_spark_matches_sql(spark):
    page = pipeline.Run()
    page.run()
    bad = page.clean_checks[2]["holdable"][0]
    page.hold(bad["ndc"], bad["effective_date"], "package price")

    holds = spark.createDataFrame([(bad["ndc"], bad["effective_date"])], "ndc string, effective_date string")
    prices = clean_prices(spark.createDataFrame(data.drug_file()), holds)
    got = sorted((r.claim_id, r.drug_name, round(r.list_amount, 4)) for r in price_fills(spark.createDataFrame(data.claims()), prices).collect())
    want = page.con.execute("select claim_id, drug_name, round(list_amount, 4) from fct_claim_fills order by 1").fetchall()
    assert got == want
