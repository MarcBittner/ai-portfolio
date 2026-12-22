# erp-3pl-lakehouse-close

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://erp-3pl-lakehouse-close-demo.tanglement.dev

![held week with the three totals, the checks and the order lines that disagree](docs/screenshot.png)

A drinks brand takes orders in its ERP, ships through a third-party warehouse (3PL) and hears from retailers how many cans sold. Finance, Supply Chain and Sales each read a different file, so their numbers disagree. This demo loads the files into one set of tables, lists every order line that does not match, and holds the week until it does. All data is invented.

## Try it

1. Press **Reset**, then **1. Load Monday files**. The banner reads **Week held** with 3 failing checks, and the order lines that disagree are at the top of the table.
2. Under the checks, next to **Warehouse code WH-GNL-12B is**, choose **Ginger Lime 12 pack** and press **Save mapping**. One check turns to PASS.
3. Press **2. Load Tuesday corrections**. The banner reads **Week ready to publish**. Under **Store master history (type 2)**, store S04 now has two rows: Central until 9 March, East after.
4. Press **3. Replay last load**. Under **What the last load changed** it says the replay changed **0** silver rows.

## Why it is built this way

- Silver tables are merged on the business key and only a newer `updated_at` changes a row. A resent file does nothing, and an older file cannot undo a correction.
- A row that cannot be read (a case count typed `3O`) goes to quarantine with the reason. It is not guessed, and the week stays held until a good version arrives.
- An unknown item code stays visible as its own line. A person maps it once in the crosswalk and the gold tables are rebuilt.
- Each order line keeps the store's region as of the order date, so moving a store does not rewrite past results.

## Technical details

- Python 3.12 and FastAPI. Real Delta Lake tables written with delta-rs: bronze keeps every raw row, silver is merged, gold is rebuilt from SQL files in `src/lakeclose/sql`.
- `spark/job.py` is a PySpark version of the load: Delta Lake `MERGE` into silver, then the same gold SQL files. A test checks that it produces the same gold rows as the demo. That test needs Java and the `spark` extra, so it is skipped in CI. The job has been run on a local Spark, not on a Databricks workspace.
- The live demo runs delta-rs, not Spark, so it fits in a small container.
- Tests (pytest): each reason a week is held, the path to ready, replay safety, store history and the API.
- Not included: real ERP or 3PL connectors, orchestration, access control, sign-in. Visitors share one set of tables, reset on restart.

```sh
docker build -t lakeclose . && docker run -p 8080:8080 lakeclose
```

To run the Spark comparison: `pip install -e '.[dev,spark]' && pytest tests/test_spark_parity.py`
