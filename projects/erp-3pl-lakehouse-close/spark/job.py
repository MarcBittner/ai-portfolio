"""PySpark version of the load: Delta Lake MERGE into silver, then the same gold SQL files.

    python spark/job.py /tmp/lake monday tuesday
"""

import sys
from pathlib import Path

from delta import DeltaTable, configure_spark_with_delta_pip
from pyspark.sql import SparkSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lakeclose import feeds, rules
from lakeclose.pipeline import GOLD, SILVER, SQL


def session():
    builder = (
        SparkSession.builder.appName("lakeclose").master("local[2]")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
    )
    return configure_spark_with_delta_pip(builder).getOrCreate()


def ddl(name):
    return ", ".join(f"{f.name} {'bigint' if str(f.type) == 'int64' else 'string'}" for f in SILVER[name])


def merge(spark, root, name, rows):
    path = f"{root}/silver/{name}"
    schema = ddl(name)
    if not DeltaTable.isDeltaTable(spark, path):
        spark.createDataFrame([], schema).write.format("delta").save(path)
    if not rows:
        return
    columns = SILVER[name].names
    source = spark.createDataFrame([tuple(r.get(c) for c in columns) for r in rows], schema)
    on = " and ".join(f"t.{k} = s.{k}" for k in rules.KEYS[name])
    (DeltaTable.forPath(spark, path).alias("t").merge(source.alias("s"), on)
     .whenMatchedUpdateAll("s.updated_at > t.updated_at").whenNotMatchedInsertAll().execute())


def run(spark, root, batches):
    merge(spark, root, "crosswalk", feeds.feed_crosswalk())
    for batch in batches:
        for feed, rows in feeds.BATCHES[batch]().items():
            good, _ = rules.split(feed, rows)
            merge(spark, root, feed, good)
    for name in SILVER:
        spark.read.format("delta").load(f"{root}/silver/{name}").createOrReplaceTempView(name)
    out = {}
    for name in GOLD:
        frame = spark.sql((SQL / f"{name}.sql").read_text())
        frame.write.format("delta").mode("overwrite").save(f"{root}/gold/{name}")
        frame.createOrReplaceTempView(name)
        out[name] = [row.asDict() for row in frame.collect()]
    return out


if __name__ == "__main__":
    result = run(session(), sys.argv[1], sys.argv[2:] or ["monday"])
    for row in result["order_recon"]:
        print(row)
