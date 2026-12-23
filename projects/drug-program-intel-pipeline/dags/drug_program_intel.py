"""Airflow wrapper around the same step functions the app runs. Needs DATABASE_URL and drugintel on the path."""
from datetime import datetime, timedelta

from airflow.decorators import dag, task
from airflow.models.param import Param

from drugintel import pipeline, sample


@dag(schedule="@weekly", start_date=datetime(2026, 1, 1), catchup=False, max_active_runs=1,
     default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
     params={"batch": Param("weekly", enum=list(sample.BATCHES))})
def drug_program_intel():
    @task
    def load(params: dict) -> dict:
        return {"run_id": pipeline.start(params["batch"]), "ids": pipeline.load(params["batch"])}

    @task
    def extract(job: dict) -> dict:
        results = pipeline.extract_batch(job["run_id"], job["ids"], pipeline.default_chat())
        return {"run_id": job["run_id"], "results": results}

    @task
    def check_and_publish(job: dict) -> None:
        import time

        status = pipeline.finish(job["run_id"], job["results"], time.monotonic())
        if status != "published":
            raise ValueError(f"run {job['run_id']} {status}: see its checks")

    check_and_publish(extract(load()))


drug_program_intel()
