# The curated step of src/oneanswer/lake.py as PySpark, for a Microsoft Fabric notebook.
# It expects the raw tables lms_attempts and hr_people and writes completion_by_person, partitioned by firm.
from datetime import date

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

ZONES = {"bluefinch": "America/Chicago", "quillon": "America/New_York"}
COURSE = "yearly"
PASS_MARK = 80


def clean(lms: DataFrame, hr: DataFrame) -> tuple[DataFrame, DataFrame]:
    zone = F.create_map(*[F.lit(x) for pair in ZONES.items() for x in pair])[F.col("client_id")]

    def local_day(column: str):
        return F.to_date(F.from_utc_timestamp(F.col(column), zone))

    attempts = lms.where(F.col("client_id").isin(list(ZONES))).select(
        "attempt_id", "account_id", "staff_no", "client_id", "course_code",
        F.when(F.col("test_score") >= PASS_MARK, local_day("tested_at")).alias("passed_on"),
        local_day("last_page_at").alias("last_page_on"))
    people = hr.select("staff_no", "client_id", "job_title", "home_clinic", "hired_on", "left_on")
    return attempts, people


def curate(attempts: DataFrame, people: DataFrame, through: date) -> DataFrame:
    """One row for each person of each firm, whatever the number of attempts, logins or clinics."""
    def latest(column: str):
        return F.max(F.when(F.col(column) <= F.lit(through), F.col(column))).alias(column)

    done = (attempts.where(F.col("course_code") == COURSE)
            .groupBy("client_id", "staff_no").agg(latest("passed_on"), latest("last_page_on")))
    return (people.join(done, on=["client_id", "staff_no"], how="left")
            .withColumn("employed", F.col("left_on").isNull() | (F.col("left_on") > F.lit(through)))
            .select("client_id", "staff_no", "job_title", "home_clinic", "employed", "passed_on", "last_page_on"))


def run(spark: SparkSession, raw: str, curated: str, through: date) -> None:
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    lms = spark.read.format("delta").load(f"{raw}/lms_attempts")
    hr = spark.read.format("delta").load(f"{raw}/hr_people")
    table = curate(*clean(lms, hr), through)
    table.write.format("delta").mode("overwrite").partitionBy("client_id").save(f"{curated}/completion_by_person")


if __name__ == "__main__":
    # In a Fabric notebook `spark` exists already and the lakehouse's Tables folder holds the data.
    run(SparkSession.builder.getOrCreate(), "Tables/raw", "Tables/curated", date.today())
