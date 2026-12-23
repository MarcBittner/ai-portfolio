"""Airflow / MWAA schedule for the nightly Spark job."""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="tenant_daily_sales",
    start_date=datetime(2026, 12, 1),
    schedule="0 8 * * *",
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
) as dag:
    BashOperator(
        task_id="run_spark_job",
        bash_command="python -m tenantsales.spark_job --output {{ var.value.silver_path }}",
        sla=timedelta(hours=2),
    )
