"""Runs each generated SQL in a local Spark and in DuckDB and compares every row. Needs pyspark and Java, so it is run by
hand: python tests/spark_parity.py"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from pyspark.sql import SparkSession

from navcheck.config import Config
from navcheck.feeds import load_history
from navcheck.replay import TABLES, History
from navcheck.sample_data import sample
from navcheck.sqlgen import build_sql

spark = SparkSession.builder.master("local[2]").config("spark.sql.shuffle.partitions", 2).config(
    "spark.ui.enabled", False).getOrCreate()
spark.sparkContext.setLogLevel("ERROR")
files = load_history(**sample()["files"])
history = History(files)
for (name, columns), rows in zip(TABLES.items(), (files.nav, files.benchmark, files.distributions, files.errors)):
    spark.createDataFrame(rows, columns.replace("VARCHAR", "STRING")).createOrReplaceTempView(name)

wrong = runs = 0
for paid, missing, days, by_class in itertools.product(
        ("ignore", "add_back"), ("pass", "not_tested"), (0, 2), ({}, {"Short-term bond": 15, "Small cap equity": 57.5})):
    c = Config.model_validate({"tolerance_bps": {"default": 50, "by_asset_class": by_class}, "distributions": paid,
                               "when_input_missing": missing, "unchanged_nav_days": days})
    ours = history.replay(c).rows
    theirs = [r.asDict() for r in spark.sql(build_sql(c)).collect()]
    runs += 1
    for a, b in itertools.zip_longest(ours, theirs, fillvalue={}):
        same = all(a.get(k) == b.get(k) for k in ("fund", "result", "reason")) and a.get("nav_date") == str(b.get("nav_date"))
        near = all((a.get(k) is None) == (b.get(k) is None) and abs((a.get(k) or 0) - (b.get(k) or 0)) <= 2e-4
                   for k in ("fund_move_bps", "benchmark_move_bps", "difference_bps", "tolerance_bps"))
        wrong += not (same and near)
print(f"Spark {spark.version}: {runs} settings, {runs * len(ours)} rows compared, {wrong} different")
sys.exit(wrong > 0)
