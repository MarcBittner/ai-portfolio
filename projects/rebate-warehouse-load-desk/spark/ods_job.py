"""The operational data store step as a PySpark job, for volumes one process cannot hold.

python spark/ods_job.py landing.jsonl ods_out/
"""
import sys

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

EVENT = "batch INT, seq INT, system STRING, entity STRING, key STRING, op STRING, payload MAP<STRING,STRING>"


def read_events(spark: SparkSession, path: str) -> DataFrame:
    return spark.read.schema(EVENT).json(path)


def to_ods(events: DataFrame) -> DataFrame:
    """Newest change per source record; repeats and older late arrivals drop out."""
    newest = Window.partitionBy("system", "entity", "key").orderBy(F.col("seq").desc(), F.col("batch"))
    return events.withColumn("rn", F.row_number().over(newest)).where("rn = 1").drop("rn")


if __name__ == "__main__":
    session = SparkSession.builder.appName("ods").getOrCreate()
    to_ods(read_events(session, sys.argv[1])).write.mode("overwrite").partitionBy("entity").parquet(sys.argv[2])
    session.stop()
