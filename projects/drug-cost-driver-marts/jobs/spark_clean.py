"""PySpark form of the drug file cleaning and the as-of-date price join, for full claim volumes.

tests/test_spark.py holds it to the same rows as the dbt models.
"""

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F


def clean_prices(drug_file: DataFrame, holds: DataFrame) -> DataFrame:
    parts = F.split("ndc", "-")
    ndc11 = F.when(F.size(parts) == 3, F.concat(parts[0], F.lpad(parts[1], 4, "0"), parts[2])).otherwise(F.col("ndc"))
    by_date = Window.partitionBy("ndc").orderBy("effective_date")
    held = holds.select("ndc", F.to_date("effective_date").alias("effective_date"), F.lit(True).alias("held"))
    return (
        drug_file.withColumn("ndc", ndc11)
        .withColumn("effective_date", F.to_date("effective_date"))
        .dropDuplicates()
        .withColumn("previous_price", F.lag("unit_price").over(by_date))
        .withColumn("next_effective_date", F.lead("effective_date").over(by_date))
        .join(held, ["ndc", "effective_date"], "left")
        .withColumn("unit_price", F.when(F.col("held"), F.col("previous_price")).otherwise(F.col("unit_price")))
        .drop("held", "previous_price")
    )


def price_fills(claims: DataFrame, prices: DataFrame) -> DataFrame:
    c, p = claims.alias("c"), F.broadcast(prices).alias("p")
    fill = F.to_date("c.fill_date")
    on = (
        (F.col("c.ndc") == F.col("p.ndc"))
        & (fill >= F.col("p.effective_date"))
        & (F.col("p.next_effective_date").isNull() | (fill < F.col("p.next_effective_date")))
    )
    return c.join(p, on, "inner").select(
        "c.claim_id", "p.drug_name", "c.paid_amount", (F.col("c.quantity") * F.col("p.unit_price")).alias("list_amount")
    )
