"""The repaired job in PySpark. The tests hold it to the same answer as the page."""
from pyspark.sql import Window
from pyspark.sql import functions as F

from .data import MONTHS


def build(spark, spans, claims):
    spans_df = spark.createDataFrame(spans, "member string, plan string, start int, end int")
    claims_df = spark.createDataFrame(claims, "line int, claim string, member string, month int, "
                                              "received string, cents long")
    newest = Window.partitionBy("claim").orderBy(F.desc("received"), F.desc("line"))
    kept = claims_df.withColumn("n", F.row_number().over(newest)).where("n = 1")
    member_months = (spans_df.withColumn("month", F.explode(F.sequence("start", "end")))
                     .groupBy("member", "month").agg(F.first("plan").alias("plan")))
    paid = kept.join(member_months, ["member", "month"]).groupBy("month", "plan").agg(
        F.count("*").alias("claims"), F.sum("cents").alias("paid"))
    counted = member_months.groupBy("month", "plan").agg(F.count("*").alias("member_months"))
    rows = counted.join(paid, ["month", "plan"], "left").fillna(0, ["claims", "paid"]).collect()
    return {(MONTHS[r.month - 1], r.plan): (r.member_months, r.claims, r.paid) for r in rows}
