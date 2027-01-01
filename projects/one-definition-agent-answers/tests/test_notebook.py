"""Runs the Fabric notebook step in a local Spark on the same raw Delta tables. Needs the "spark" extra."""

import sys
from pathlib import Path

import pytest

pytest.importorskip("pyspark")
delta = pytest.importorskip("delta")

from pyspark.sql import SparkSession  # noqa: E402

from oneanswer import contract, seed  # noqa: E402

sys.path.insert(0, str(Path(__file__).parents[1] / "notebooks"))
import curate_completions as notebook  # noqa: E402


def test_the_notebook_gives_the_same_rows(lake, tmp_path):
    builder = (SparkSession.builder.master("local[2]")
               .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
               .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
               .config("spark.driver.memory", "1g").config("spark.sql.shuffle.partitions", "4")
               .config("spark.ui.enabled", "false"))
    spark = delta.configure_spark_with_delta_pip(builder).getOrCreate()
    try:
        notebook.run(spark, str(lake.root / "arrived" / "raw"), str(tmp_path), seed.THROUGH[1])
        theirs = spark.read.format("delta").load(str(tmp_path / contract.CURATED))
        columns = ["client_id", "staff_no", "job_title", "home_clinic", "employed", "passed_on", "last_page_on"]
        from_spark = sorted(tuple(row) for row in theirs.select(*columns).collect())
        ours = [row for firm in seed.FIRMS for row in lake.curated(firm, "arrived")[0].select(columns).rows()]
        assert from_spark == sorted(ours)
    finally:
        spark.stop()


def test_the_notebook_uses_the_same_zones_and_pass_mark():
    assert notebook.ZONES == {firm: zone for firm, (_, zone) in seed.FIRMS.items()}
    assert notebook.PASS_MARK == contract.setting(contract.for_signs(contract.Signs()), "passMark")
