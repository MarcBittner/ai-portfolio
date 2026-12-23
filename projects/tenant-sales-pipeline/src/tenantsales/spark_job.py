"""Run one night of the pipeline on Spark: `python -m tenantsales.spark_job --scenario clean --output out/`."""

import argparse

from pyspark.sql import SparkSession

from .pipeline import SCENARIOS, Pipeline


class SparkEngine:
    def __init__(self, spark: SparkSession) -> None:
        self.spark = spark

    def load(self, name: str, schema: dict[str, str], rows: list[dict]) -> None:
        ddl = ", ".join(f"{column} {kind}" for column, kind in schema.items())
        data = [
            tuple(float(row[c]) if kind == "double" and row.get(c) is not None else row.get(c)
                  for c, kind in schema.items())
            for row in rows
        ]
        self.spark.createDataFrame(data, ddl).createOrReplaceTempView(name)

    def query(self, sql: str) -> list[dict]:
        return [row.asDict() for row in self.spark.sql(sql).collect()]


def session() -> SparkSession:
    return (
        SparkSession.builder.appName("tenant-daily-sales")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS, default="clean")
    parser.add_argument("--output", help="folder or s3:// prefix for the silver table as partitioned Parquet")
    args = parser.parse_args()
    spark = session()
    pipeline = Pipeline(SparkEngine(spark))
    pipeline.run(args.scenario)
    for mall in pipeline.gold:
        print(mall)
    if args.output:
        frame = spark.createDataFrame(
            [{**row, "net_sales": float(row["net_sales"])} for row in pipeline.silver])
        frame.write.mode("overwrite").partitionBy("business_date").parquet(args.output)


if __name__ == "__main__":
    main()
