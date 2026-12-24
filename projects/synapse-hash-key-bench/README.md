# Synapse Hash Key Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://synapse-hash-key-bench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A Synapse dedicated SQL pool spreads each table over 60 distributions. If one value of the chosen column is very
common, one distribution gets far more rows and the rest wait for it. Changing the column means rebuilding the table.
This app counts where the rows land, costs the week's queries, and says which tables to rebuild first.

**Live demo: [synapse-hash-key-bench-demo.tanglement.dev](https://synapse-hash-key-bench-demo.tanglement.dev)**

The store, its orders and its customers are invented.

![Order lines on 60 distributions, one of them far too full](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/synapse-hash-key-bench/docs/screenshot.png)

## Try it

1. Look at **Tables today**. Orders without an account all carry `customer_key` = -1, so one red bar holds 23.1% of the order lines.
2. Press **Show what to rebuild first**. It picks "Rebuild 2 tables". The week falls from 1,313 GB of work to 108 GB. The page says why, and shows the bars after the rebuild.
3. Open **Show the change script** for the T-SQL: new table, statistics, row count check, swap and undo.
4. Press **Use this design**, then "Rebuild 2 tables" once more. Now `fact_card_payment` matters: its order number is text, so it does not sit with the orders.
5. Press **Reset sample data**. Set **Orders without an account** to 0% and the runs of **Customers due for a refill** to 3000. The order lines now stay on the customer.

## What it does

| Part | What it does |
|---|---|
| Tables today | Rows, distribution and fullest share of each table, with the 60 bars |
| What to rebuild first | The best design for one rebuild, two rebuilds and so on, with reasons and script |
| The week's queries | Runs, GB read and GB moved. Open one to see its steps or edit its SQL |
| Check a key from your own pool | Paste your largest keys and the size of the table, and see how the rows spread |

## Why it is built this way

- **Skew is counted, not estimated.** The sample rows are hashed into 60 places and counted, for each key and each joined result. The sample has 300,000 order lines, and one row of a large table stands for 500.
- **Each query gets the cheapest plan the rules allow.** The planner tries the join orders, and for each join a shuffle, a broadcast or no move. It is a model of the pool's optimizer, not the optimizer itself.
- **The next rebuild has to earn its place.** The search compares the possible designs of the six tables. A further rebuild is listed only if it saves 1% of today's week for each table it adds. Indexes and partitions are not compared.
- **A number kept as text is caught.** The sample has one such column, the order number of the card payments. Equal order numbers of different types land in different places. The script rebuilds the column as `BIGINT`, says how many values are no numbers, and keeps their text.
- **The assumption about moving data is yours.** The app counts a moved GB like four that are read. That is a guess, not a measurement. You can change it, and the order of the rebuilds may change with it.

![Before and after a rebuild, with the cost of each query](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/synapse-hash-key-bench/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[SQL reader]
  R --> D[(DuckDB with sample rows)]
  D -->|rows in each distribution| P[Planner]
  P --> S[Search over designs]
  S --> T[T-SQL script]
  A --> K[Pasted key counts]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI |
| Counting and SQL parsing | DuckDB, NumPy |
| Page | TypeScript, React 19, Vite |
| Tests | pytest with plans costed by hand, Vitest for the page's sentences |

## Run it

Needs Docker, or Python 3.11 for the tests.

```bash
docker build -t synapse-hash-key-bench .
docker run --rm -d -p 8080:8080 synapse-hash-key-bench
curl --retry 10 --retry-all-errors http://localhost:8080/health
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Work:** runs × (GB read + 4 × GB moved). A step counts the GB that its busiest distribution reads, joins or receives. Widths are uncompressed, and text counts as half full. Seconds are not predicted.
- **Privacy:** the server writes no file. Counts for the SQL you send stay in memory until newer ones push them out or it restarts. The browser tab keeps your changes.
- **SQL it reads:** one SELECT with up to 5 tables, JOIN and LEFT JOIN on equal columns, WHERE and GROUP BY. It refuses subqueries, WITH, UNION and window functions with a sentence, and joins that need too much memory or time.
- **Hash:** DuckDB's hash stands in for the pool's own. The share of a common value is the same, the number of its distribution is not.
- **Pasted keys:** up to 20,000. The rows of the other keys are taken as evenly spread.
- **Replicated tables:** offered up to 2 GB. Building the copies again after each load is part of the week.
- **Not included:** a connection to a real pool, partitions, Spark pools, load on the pool from several queries at once. The script was not run on Synapse.
