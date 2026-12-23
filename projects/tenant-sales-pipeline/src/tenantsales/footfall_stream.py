"""Spark Structured Streaming form of the door counter feed: watermark, de-duplicate, count by hour."""

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

SCHEMA = "event_id string, mall_id string, event_time timestamp, visitors int"


def hourly(events: DataFrame, watermark: str = "20 minutes") -> DataFrame:
    return (
        events.withWatermark("event_time", watermark)
        .dropDuplicatesWithinWatermark(["event_id"])
        .groupBy("mall_id", F.window("event_time", "1 hour").alias("window"))
        .agg(F.sum("visitors").alias("visitors"))
    )


def start(spark: SparkSession, source: str, sink: str, checkpoint: str):
    events = spark.readStream.schema(SCHEMA).json(source)
    return (
        hourly(events)
        .writeStream.outputMode("append")
        .format("parquet")
        .option("checkpointLocation", checkpoint)
        .trigger(availableNow=True)
        .start(sink)
    )
