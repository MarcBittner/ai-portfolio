"""Raw files to raw, cleaned and ready tables, in PySpark local mode. Runs when the package is built."""

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

from gaugetrace.plant import PSI_PER_BAR

PLANT_ZONE = "America/Chicago"
RAW_FILES = ["readings", "check_readings", "gauge_log", "calibration", "models", "serials", "returns",
             "orders", "order_lines", "shipments", "shipment_lines"]


def session() -> SparkSession:
    return (SparkSession.builder.master("local[2]").appName("gaugetrace")
            .config("spark.driver.memory", "1g")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.parquet.outputTimestampType", "TIMESTAMP_MICROS")
            .getOrCreate())


def local_to_utc(column: str):
    """A wall-clock stamp from the plant, as UTC without a zone."""
    return F.to_utc_timestamp(F.to_timestamp(column), PLANT_ZONE).cast("timestamp_ntz")


def to_unit(value: str, unit: str, target):
    """psi and bar to the unit the instrument is specified in."""
    v = F.col(value).cast("double")
    return (F.when(F.col(unit) == target, v)
            .when(F.col(unit) == "bar", v * PSI_PER_BAR)
            .otherwise(v / PSI_PER_BAR))


def with_life(df: DataFrame, returns: DataFrame, day: str, keys: list[str]) -> DataFrame:
    """A returned and repaired instrument starts a second life under the same serial number."""
    before = (df.select(*keys, day).distinct()
              .join(returns, "serial", "left")
              .groupBy(*keys, day)
              .agg(F.count(F.when(F.col("returned_on") <= F.col(day), 1)).alias("n")))
    return df.join(before, [*keys, day]).withColumn("life", (F.col("n") + 1).cast("int")).drop("n")


def clean_readings(raw: DataFrame, serials: DataFrame, models: DataFrame, returns: DataFrame) -> DataFrame:
    # Sent twice: keep what arrived first.
    first = Window.partitionBy("test_id", "point_pct").orderBy("received_utc")
    df = raw.withColumn("n", F.row_number().over(first)).filter("n = 1").drop("n")
    # A computer left on summer time is an hour ahead of the server that received the result.
    df = df.withColumn("stamped_utc", local_to_utc("local_time"))
    ahead_h = F.round((F.unix_timestamp(F.col("stamped_utc").cast("timestamp"))
                       - F.unix_timestamp(F.to_timestamp("received_utc"))) / 3600).cast("int")
    df = (df.withColumn("clock_ahead_hours", F.greatest(ahead_h, F.lit(0)))
          .withColumn("tested_utc", F.expr("stamped_utc - make_dt_interval(0, clock_ahead_hours)")))
    df = (df.join(serials, "serial").join(models.select("model", F.col("unit").alias("model_unit")), "model")
          .withColumn("gauge_value", to_unit("gauge_value", "unit", F.col("model_unit")))
          .withColumn("device_value", to_unit("device_value", "unit", F.col("model_unit")))
          .withColumn("tested_on", F.to_date("tested_utc"))
          .withColumn("point_pct", F.col("point_pct").cast("int")))
    df = with_life(df, returns, "tested_on", ["serial"])
    return df.select("test_id", "serial", "life", "stand", "tested_utc", "point_pct", "gauge_value",
                     "device_value", F.col("unit").alias("recorded_unit"), "local_time", "clock_ahead_hours")


def run(raw_dir: Path, out_dir: Path) -> None:
    spark = session()
    spark.sparkContext.setLogLevel("ERROR")

    def save(df: DataFrame, layer: str, name: str) -> None:
        df.coalesce(1).write.mode("overwrite").parquet(str(out_dir / layer / name))

    raw = {n: spark.read.option("header", True).csv(str(raw_dir / f"{n}.csv")) for n in RAW_FILES}
    for name, df in raw.items():
        save(df, "raw", name)

    returns = raw["returns"].select("serial", F.to_date("returned_on").alias("returned_on"))
    models = raw["models"].select("model", "unit", F.col("range_max").cast("double").alias("range_max"),
                                  F.col("limit_pct").cast("double").alias("limit_pct"))
    readings = clean_readings(raw["readings"], raw["serials"], models, returns)
    gauge_log = raw["gauge_log"].select(
        "gauge", "stand", local_to_utc("from_local").alias("from_utc"), local_to_utc("to_local").alias("to_utc"))
    shipments = raw["shipments"].select(
        "shipment_id", "order_no", F.to_date("shipped_on").alias("shipped_on"),
        F.to_date("promised_on").alias("promised_on"), F.to_date("delivered_on").alias("delivered_on"))
    lines = (raw["shipment_lines"].join(shipments.select("shipment_id", "shipped_on"), "shipment_id")
             .withColumn("line_no", F.col("line_no").cast("int")))
    # A shipment that has not left yet holds the instrument's latest life.
    lines = lines.withColumn("shipped_on", F.coalesce("shipped_on", F.lit("2099-01-01").cast("date")))
    lines = with_life(lines, returns, "shipped_on", ["serial"]).select("shipment_id", "serial", "life", "line_no")
    checks = (raw["check_readings"]
              .withColumn("measured_utc", local_to_utc("local_time"))
              .withColumn("day", F.to_date("local_time"))
              .withColumn("value_psi", to_unit("value", "unit", F.lit("psi"))))
    calibration = raw["calibration"].select(
        "gauge", F.to_date("last_good_on").alias("last_good_on"), F.to_date("found_on").alias("found_on"),
        "certificate", F.col("low_pct_of_reading").cast("double").alias("low_pct"),
        F.col("uncertainty_pct").cast("double").alias("uncertainty_pct"))
    cleaned = {
        "readings": readings,
        "serials": raw["serials"],
        "models": models,
        "gauge_log": gauge_log,
        "calibration": calibration,
        "orders": raw["orders"],
        "order_lines": raw["order_lines"].select(
            "order_no", F.col("line_no").cast("int").alias("line_no"), "model", F.col("qty").cast("int").alias("qty")),
        "shipments": shipments,
        "shipment_lines": lines,
        "check_readings": checks.select("day", "stand", "measured_utc", "value_psi"),
    }
    for name, df in cleaned.items():
        save(df, "cleaned", name)

    # Ready: the check piece by day and gauge (not by stand), which is what the search reads.
    on = [checks.stand == gauge_log.stand, checks.measured_utc >= gauge_log.from_utc,
          checks.measured_utc < gauge_log.to_utc]
    daily = checks.join(gauge_log, on).groupBy("day", "gauge").agg(F.avg("value_psi").alias("value_psi"))
    save(daily.orderBy("day", "gauge"), "ready", "check_by_gauge")
    spark.stop()
