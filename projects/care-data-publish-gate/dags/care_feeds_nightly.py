"""Airflow DAG for the nightly partner feeds. A failed check stops the run before publish."""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, task

DBT = Path(os.environ.get("CARE_DBT_DIR", Path(__file__).resolve().parents[1] / "dbt"))
DATA = Path(os.environ.get("CARE_DATA_DIR", "/tmp/care-feeds"))
WAREHOUSE = DATA / "warehouse.duckdb"


@dag(
    schedule="0 3 * * *",
    start_date=datetime(2026, 3, 1),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 0, "execution_timeout": timedelta(minutes=15)},
    params={"batch": "clean"},
)
def care_feeds_nightly():
    @task
    def extract_feeds(params: dict) -> None:
        from caregate import feeds, pipeline

        DATA.mkdir(parents=True, exist_ok=True)
        con = pipeline.connect(WAREHOUSE)
        pipeline.extract_feeds(con, feeds.build(params["batch"]))
        con.close()

    @task
    def check_contracts() -> None:
        from caregate import pipeline

        con = pipeline.connect(WAREHOUSE)
        breaks = pipeline.check_contracts(con)
        con.close()
        if breaks:
            raise ValueError(f"feed contract broken: {breaks}")

    @task.bash(env={"DUCKDB_PATH": str(WAREHOUSE)}, append_env=True)
    def dbt_run() -> str:
        return f"dbt run --project-dir {DBT} --profiles-dir {DBT} --target-path {DATA}/target --log-path {DATA}/logs"

    @task.bash(env={"DUCKDB_PATH": str(WAREHOUSE)}, append_env=True)
    def dbt_test() -> str:
        return f"dbt test --project-dir {DBT} --profiles-dir {DBT} --target-path {DATA}/target --log-path {DATA}/logs"

    @task
    def publish() -> None:
        from caregate import pipeline

        con = pipeline.connect(WAREHOUSE)
        marts = pipeline.publish(con)
        con.close()
        staged = DATA / "published.json.tmp"
        staged.write_text(json.dumps(marts, default=str))
        staged.replace(DATA / "published.json")

    extract_feeds() >> check_contracts() >> dbt_run() >> dbt_test() >> publish()


care_feeds_nightly()
