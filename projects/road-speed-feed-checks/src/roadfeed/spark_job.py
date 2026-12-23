"""The same cleaning and 15-minute aggregation as pipeline.py, written for Spark.

tests/test_spark.py holds the two to the same answer on local Spark.
"""
from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from . import data
from .pipeline import DUP_KEYS, KMH_PER_MPH, MATCH_M, MIN_VEHICLES


def segments_frame(spark: SparkSession) -> DataFrame:
    rows = [(s, float(a[0]), float(a[1]), float(b[0]), float(b[1])) for s, _, _, a, b in data.SEGMENTS]
    return spark.createDataFrame(rows, "segment_id string, ax double, ay double, bx double, by double")


def clean(raw: DataFrame, fixes: DataFrame) -> DataFrame:
    """fixes has columns batch_id and fix, one row for each batch that needs one."""
    df = raw.join(F.broadcast(fixes), "batch_id", "left").fillna("none", ["fix"])
    copy = F.row_number().over(Window.partitionBy(*DUP_KEYS).orderBy(F.lit(1)))
    df = df.withColumn("copy", copy).filter(~((F.col("fix") == "dedupe") & (F.col("copy") > 1)))
    naive = F.to_timestamp(F.regexp_replace("ts_raw", "Z$", ""), "yyyy-MM-dd'T'HH:mm:ss")
    local = (~F.col("ts_raw").endswith("Z")) & (F.col("fix") == "local_time")
    df = df.withColumn("ts_utc", F.when(local, F.to_utc_timestamp(naive, data.TZ.key)).otherwise(naive))
    kmh = F.col("fix") == "kmh"
    return df.withColumn("mph", F.when(kmh, F.col("speed") / KMH_PER_MPH).otherwise(F.col("speed")))


def match(df: DataFrame, segments: DataFrame) -> DataFrame:
    df = df.withColumn("ping", F.monotonically_increasing_id())
    px = (F.col("lon") - data.ORIGIN[1]) * data.M_PER_DEG_LON
    py = (F.col("lat") - data.ORIGIN[0]) * data.M_PER_DEG_LAT
    dx, dy = F.col("bx") - F.col("ax"), F.col("by") - F.col("ay")
    t = ((px - F.col("ax")) * dx + (py - F.col("ay")) * dy) / (dx * dx + dy * dy)
    t = F.greatest(F.lit(0.0), F.least(F.lit(1.0), t))
    dist = F.hypot(px - F.col("ax") - t * dx, py - F.col("ay") - t * dy)
    pairs = df.crossJoin(F.broadcast(segments)).withColumn("dist", dist).filter(F.col("dist") <= MATCH_M)
    nearest = Window.partitionBy("ping").orderBy("dist", "segment_id")
    return pairs.withColumn("rank", F.row_number().over(nearest)).filter("rank = 1")


def segment_speeds(matched: DataFrame, published: list[str]) -> DataFrame:
    """Session time zone must be UTC."""
    df = matched.filter(F.col("batch_id").isin(published)).dropDuplicates(DUP_KEYS)
    local = F.from_utc_timestamp("ts_utc", data.TZ.key)
    df = df.filter((F.to_date(local) == F.lit(data.DAY.date())) & F.hour(local).isin(list(data.HOURS)))
    minute = F.floor(F.minute(local) / 15) * 15
    slot = F.format_string("%02d:%02d", F.hour(local), minute.cast("int"))
    return (
        df.withColumn("slot", slot)
        .groupBy("segment_id", "slot")
        .agg(F.median("mph").alias("mph"), F.countDistinct("device_id").alias("vehicles"))
        .filter(F.col("vehicles") >= MIN_VEHICLES)
    )


def main(spark: SparkSession, input_path: str, output_path: str, fixes: dict[str, str], held: list[str]) -> None:
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    raw = spark.read.parquet(input_path)
    fix_rows = spark.createDataFrame(list(fixes.items()) or [("", "none")], "batch_id string, fix string")
    published = [r.batch_id for r in raw.select("batch_id").distinct().collect() if r.batch_id not in held]
    matched = match(clean(raw, fix_rows), segments_frame(spark))
    segment_speeds(matched, published).write.mode("overwrite").parquet(output_path)
