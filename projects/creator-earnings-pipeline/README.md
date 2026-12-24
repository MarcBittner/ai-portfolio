# Creator Earnings Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://creator-earnings-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

Brands pay creators a share of the sales their links bring in. Someone has to decide each
morning whether yesterday's numbers are right enough to pay from. This app loads five days of
clicks, orders and returns, credits orders to creators, checks the result, and answers yes or no.

**Live demo: [creator-earnings-pipeline-demo.tanglement.dev](https://creator-earnings-pipeline-demo.tanglement.dev)**

All creators, brands, shoppers and orders are invented.

![Day 1 is safe to publish, with four checks passed and the earnings of each creator below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-earnings-pipeline/docs/main.webp)

## Try it

1. The page opens on day 1 with **Yes. Safe to publish.** Press **Load next day**. The check **No order is paid twice** reports 30 rows that had already arrived. The brand comparison warns, because some orders are late.
2. Press **Load next day** again. The verdict turns to **No. Publishing is blocked.** One brand sent 18 prices in cents.
3. Press **Hold bad rows**. The verdict is yes again, and **Brand reconciliation** shows the sales that brand is now missing. Press the button again to release the rows.
4. Press **Load corrected file**. The real prices replace the wrong ones, and the verdict is yes.
5. Press **Load next day**. The late orders arrive. **Work this run did** shows 2 of 4 days rebuilt, and the earlier day whose commission changed.

**Start over** goes back to day 1.

## What it does

| Part | What it does |
|---|---|
| Data checks | Four tests on the loaded days, with a next step for each one that does not pass |
| Work this run did | The days rebuilt, and the orders read against a full reload |
| Creator earnings | Orders, sales and commission for each creator |
| Brand reconciliation | Each brand's own daily report beside our table, with the difference |
| The SQL that ran | The credit rule, the list of changed days, and three of the checks |

## Why it is built this way

- **A wrong price blocks publishing.** An order above 10 times its brand's usual price turns the verdict to no until it is held or corrected. A smaller mistake gets past this check: prices sent at five times the real amount still gave a yes, with only a warning from the brand comparison.
- **A resent order is paid once.** The newest copy of each order ID wins, and the build keeps one row per order. This relies on the ID. The same sale under a new ID counts as a second order and sets off only the brand warning.
- **Only the days a delivery touches are rebuilt.** SQL lists the days changed by new orders, returns or clicks. A check then compares the outcome with a full rebuild, row by row. With returns and clicks left out of that list on purpose, the check failed and blocked publishing. The saving shrinks when a delivery touches many days: day 5 rebuilds 4 of 5.
- **The SQL on the page is the SQL that runs.** The page and the pipeline read the same strings, so a finance partner can check the rule that pays people. The page leaves out the table definitions, the newest-copy view and the totals.

![The checks and the day that changed after late orders arrived](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/creator-earnings-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|day, hold, corrected| A[FastAPI]
  A --> R[Replay deliveries in order]
  G[Invented clicks, orders and returns] --> R
  R --> D[(DuckDB in memory)]
  D --> C[Four checks]
  C --> V[Publish: yes or no]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page with no framework |
| Data | DuckDB in memory, with SQL window functions for the newest copy and the last click |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/creator-earnings-pipeline`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn earnings.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Credit rule:** the last click by the same shopper on the same brand in the 7 days before the order. An order with no such click earns no commission, and a returned order loses it.
- **Privacy:** there is no sign-in. The day and the two switches live in the page and travel with each request, so visitors do not affect each other.
- **Replay:** each new mix of day and switches replays the deliveries up to that day into a fresh database. The last 32 results are kept in memory.
- **Data:** generated from a fixed seed: six creators, four brands, five days.
- **Tests:** cover resent rows, the price block, holding, the corrected file, late orders, returns, the API, and partial against full rebuild on each day.
- **Limits:** the app gives a verdict. It does not publish or pay anything.
- **Not included:** a scheduler, a permanent warehouse, sign-in, currencies.
