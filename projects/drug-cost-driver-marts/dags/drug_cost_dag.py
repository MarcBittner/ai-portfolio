"""Nightly run. A failed check stops the DAG, so the last published marts stay up."""

import os
from datetime import datetime

from airflow.sdk import dag, task


@dag(schedule="0 6 * * *", start_date=datetime(2026, 1, 1), catchup=False, max_active_runs=1)
def drug_cost_marts():
    def warehouse():
        import duckdb

        return duckdb.connect(os.environ["DUCKDB_PATH"])

    @task
    def land_files():
        from drugcost import pipeline

        with warehouse() as con:
            pipeline.land_files(con)

    @task
    def check_drug_file():
        from drugcost import pipeline

        with warehouse() as con:
            return [c["check"] for c in pipeline.check_drug_file(con) if not c["passed"]]

    @task
    def clean_drug_file():
        from drugcost import pipeline

        with warehouse() as con:
            pipeline.clean_drug_file(con)

    @task(retries=0)
    def check_clean_prices():
        from drugcost import pipeline

        with warehouse() as con:
            failed = [c["check"] for c in pipeline.check_drug_file(con, "stg_drug_prices") if not c["passed"]]
        if failed:
            raise ValueError(f"not publishing: {', '.join(failed)}")

    @task
    def build_marts():
        from drugcost import pipeline

        with warehouse() as con:
            pipeline.build_marts(con)

    land_files() >> check_drug_file() >> clean_drug_file() >> check_clean_prices() >> build_marts()


drug_cost_marts()
