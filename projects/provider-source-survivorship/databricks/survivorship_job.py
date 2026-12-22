"""PySpark job: the survivorship and SCD2 queries the web app runs, on Spark SQL.

Input tables or temp views: bronze, quarantine, rules. Output: candidates, golden_history.
"""

from pathlib import Path

from pyspark.sql import DataFrame, SparkSession

SQL_DIR = Path(__file__).resolve().parents[1] / "src" / "provider_survivorship" / "sql"


def query(name: str, as_of: int) -> str:
    return (SQL_DIR / f"{name}.sql").read_text().format(as_of=int(as_of))


def build(spark: SparkSession, as_of: int) -> tuple[DataFrame, DataFrame]:
    candidates = spark.sql(query("candidates", as_of))
    candidates.createOrReplaceTempView("candidates")
    return candidates, spark.sql(query("scd2", as_of))
