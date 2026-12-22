import os
import shutil

import pytest

pytest.importorskip("pyspark")
if not (os.environ.get("JAVA_HOME") or shutil.which("java")):
    pytest.skip("Spark needs Java", allow_module_level=True)

from lakeclose.pipeline import Lake
from spark import job


def key(r):
    return tuple(str(v) for v in r.values())


def test_spark_gold_matches_the_demo_pipeline(tmp_path):
    lake = Lake(tmp_path / "rs")
    spark = job.session()
    lake.load("monday")
    lake.load("tuesday")
    out = job.run(spark, str(tmp_path / "spark"), ["monday", "tuesday", "tuesday"])
    for name in ("order_recon", "sell_through", "dim_store"):
        assert sorted(map(key, out[name])) == sorted(map(key, lake.table("gold", name))), name
