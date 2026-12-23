# rebate-warehouse-load-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://rebate-warehouse-load-desk-demo.tanglement.dev

![rebate load desk with a blocked load](docs/screenshot.png)

A company pays customers a rebate on what they buy, at the rate written in each contract. The customers, contracts and invoices live in three different apps, and changes arrive late, twice or out of order. This desk loads them into a warehouse, works out what each customer is owed, and refuses to publish when the totals do not match billing. All data is invented.

## Try it

1. Press **Start over**. Batch 1 is loaded and **Northwind Fixtures** is owed **600.00**.
2. Press **Load next batch**. The contract rate has changed and Northwind is now owed **1,350.00**.
3. Press **Northwind Fixtures**. The February invoices keep 3.0%, the April invoice gets 5.0%, and the invoice sent twice shows **ignored**.
4. Set **Load method** to **Append every change (faulty)**. Two checks read **FAIL**, the load is blocked and the report returns to batch 1.
5. Set **Load method** back to **Merge changes by key** and press **Load next batch** twice. At batch 3 **Granite Pump Works** has 1 held line and is owed 0.00. At batch 4 its contract arrives and it is owed **775.00**.

## Why it is built this way

- The operational data store keeps the newest change for each source record, so a repeat or an older change cannot add money.
- The data vault only inserts. A correction is a new row, so last week's figure can still be explained.
- Contract rates are kept as dated versions, so a late invoice gets the rate in force on the day of the sale.
- The published total is compared with billing's own total, worked out without the warehouse. A mismatch keeps the last good report on screen.

## Technical details

- SQL on DuckDB: landing, operational data store, data vault (hubs, links, satellites with a change hash), then a star schema with a type 2 contract dimension and a sales fact at one row per invoice line. The SQL files are shown on the page.
- `spark/ods_job.py` is the operational data store step in PySpark. CI runs it and checks that it gives the same rows as the SQL. The live page runs the SQL only.
- Python 3.11 or later, FastAPI REST API (`/docs`), one HTML page. The warehouse for each batch and load method is built once in memory and only read after that, so visitors do not affect each other.
- Tests cover the totals for every batch, rate by sale date, held invoices, out-of-order changes, insert-only history, the blocked load and the API.
- Not included: a cloud warehouse such as Snowflake, a managed ETL tool such as Talend, scheduling, sign-in.

```sh
docker build -t rebate-warehouse-load-desk . && docker run -p 8080:8080 rebate-warehouse-load-desk
```
