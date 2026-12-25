# Rebate warehouse load desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rebate-warehouse-load-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)

A company pays customers a rebate on what they buy, at the rate written in each contract.
Changes come from quoting, contracts and billing apps, and arrive late, twice or out of
order. This desk loads them into a warehouse and works out what each customer is owed.

**Live demo: [rebate-warehouse-load-desk.demo.tanglement.ai](https://rebate-warehouse-load-desk.demo.tanglement.ai)**

All data is invented.

![The rebate owed by each customer with the load checks beneath](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rebate-warehouse-load-desk/docs/main.webp)

## Try it

1. Press **Start over**. Batch 1 is loaded and Northwind Fixtures is owed 600.00.
2. Press **Load next batch**. The contract rate has changed and Northwind Fixtures is now owed 1,350.00.
3. Press the name Northwind Fixtures in the table. The February invoices keep 3.0%, the April invoice gets 5.0%, and the invoice sent twice shows one copy as **ignored**.
4. Set **Load method** to **Append every change (faulty)**. Two checks read **FAIL**, the load is blocked and the report returns to batch 1.
5. Set **Load method** back to **Merge changes by key** and press **Load next batch** twice. At batch 3 Granite Pump Works has 1 held line and is owed 0.00. At batch 4 its contract arrives and it is owed 775.00.

## What it does

| Part | What it does |
|---|---|
| Rebate owed by customer | Invoice lines, sales, rebate owed and held lines, and a trace for the customer you press |
| Load checks | Sales against the billing total, no invoice line counted twice, one customer row across apps, and contract rates |
| Layers | Row counts for each table, and the rows of the one you pick, up to 200 |
| SQL | The SQL files that build the warehouse |

## Why it is built this way

- **The newest change wins.** When merging by key, the operational data store keeps one row for each source record, ranked by sequence number, so repeats and older changes drop out.
- **The data vault is only inserted into.** A newer change to an invoice line in a later batch adds a row and leaves the earlier rows as they were.
- **Contract rates are dated versions.** In the sample data, an invoice that arrives late gets the rate in force on its sale date.
- **A failed check holds the report back.** The report table shows the newest earlier batch that passes under the same load method, while the other panels show the blocked batch. A line with no contract yet only raises a warning and earns no rebate.
- **The billing total is worked out apart from the warehouse.** The limit: it compares sales amounts, so a wrong rebate rate would pass it.

![A blocked load with two failed checks and the last passing report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rebate-warehouse-load-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  A --> P[pipeline.py: load, checks, report]
  S[sources.py: invented change events] --> P
  P --> D[(DuckDB in memory)]
  Q[SQL files] --> P
  J[spark/ods_job.py: PySpark version of one step]
  S -->|in a test| J
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Warehouse | SQL on DuckDB, standing in for a cloud warehouse |
| Modelling | Operational data store, data vault with hubs, links and satellites, and a star schema |
| Second engine | PySpark, for the operational data store step |
| Page | One HTML file with its own inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/rebate-warehouse-load-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn rebatedw.api:app --port 8080
```

Then open port 8080.

## Technical details

- **Star schema:** a type 2 contract dimension, and a sales fact with one row per invoice line that is not cancelled, when merging by key.
- **PySpark:** a test compares its records and sequence numbers with the SQL step's. It is skipped unless PySpark is installed. The page runs the SQL.
- **Caching:** a warehouse is built in memory for a batch and load method, then only read. The page holds your choice of batch and method, so a reload starts again.
- **Data:** four batches of events from the quoting, contracts and billing apps.
- **API:** described at `/docs`.
- **Not included:** a cloud warehouse, a managed load tool, scheduling, sign-in.
