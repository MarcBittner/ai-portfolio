# tenant-sales-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://tenant-sales-pipeline-demo.tanglement.dev

![last night's sales by country, with Peru late](docs/screenshot.png)

A company that runs shopping malls in Chile, Peru and Colombia bills part of each store's rent as a share of its sales. If one night's sales file is late or wrong, that rent cannot be billed. This pipeline loads the files, holds the bad rows with a reason, and says which country is missing what. The malls, stores and figures are invented.

## Try it

1. Under **What happens tonight** choose **Peru's file does not arrive**, then press **Run tonight's pipeline**. Peru shows **Late**, an alert names the 24 stores, and both Peru malls show 12 stores not billable.
2. Press **Load corrected files**. Peru turns **Complete**. The load line reads 24 new and 48 unchanged.
3. Choose **Chile: resent, negative and inflated rows** and run it. **Rows held by the data contract** lists seven rows, each with why it was held.
4. Choose **Peru renames the sales column** and run it. Peru shows **Blocked** and names the missing column.
5. Choose **Chile's source times out once** and run it. **Pipeline run** shows 2 attempts for `extract_sales_files`.

## Why it is built this way

- The transformations are plain SQL files. Spark runs them in the batch job and DuckDB runs the same files in this web app, so the page stays small and quick. A test checks that both give the same figures in every scenario.
- A bad row is held and a file with a missing column is blocked whole. Guessing at a renamed column would put wrong money on an invoice.
- The load replaces rows by store and date. Running a night twice changes nothing, and a corrected file only touches its own date.
- A store is billable only when every day of the month has arrived. A partial month would under-bill without anyone seeing it.

## Technical details

- Python 3.11, SQL, PySpark 3.5, FastAPI, DuckDB, and one page of plain JavaScript.
- `pipeline.py` runs the steps: extract, contract check (`contract.json`, `sql/check.sql`), incremental merge, door counter count, publish (`sql/gold.sql`).
- `spark_job.py` runs the same night on Spark and writes the silver table as Parquet partitioned by business date, to a folder or an `s3://` prefix.
- `footfall_stream.py` is the Spark Structured Streaming form of the door counter feed, with a watermark and de-duplication. The web app replays the feed in Python.
- `dags/tenant_sales_dag.py` schedules the Spark job on Airflow or MWAA with retries and an SLA.
- Tests cover each scenario, replaying a night, the API, Spark against DuckDB, and the streaming job. The Spark tests need Java and are skipped without it.
- Not included: a real AWS account (no Glue, EMR, Kinesis, Athena or Redshift runs here), a BI tool, sign-in. The DAG has not run on a live scheduler. State is in memory, is shared by all visitors and resets on restart.

```sh
pip install -e '.[dev,spark]' && pytest -q && uvicorn tenantsales.app:app --port 8080
```
