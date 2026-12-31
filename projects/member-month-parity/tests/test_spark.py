import os
import sys

import pytest

from mmparity.data import sample
from mmparity.jobs import Fixes, distributed

pyspark = pytest.importorskip("pyspark")
jdk4py = pytest.importorskip("jdk4py")


def test_spark_job_matches_the_repaired_job():
    from mmparity import spark_job

    os.environ["JAVA_HOME"] = str(jdk4py.JAVA_HOME)
    os.environ["PYSPARK_PYTHON"] = sys.executable
    spark = (pyspark.sql.SparkSession.builder.master("local[2]")
             .config("spark.ui.enabled", "false")
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.driver.memory", "1g")
             .getOrCreate())
    spans, claims = sample()
    try:
        got = spark_job.build(spark, spans, claims)
    finally:
        spark.stop()
    want = {k: (c["member_months"], c["claims"], c["paid"])
            for k, c in distributed(spans, claims, 8, Fixes(True, True, True)).items()}
    assert got == want
