# City Feed Quality Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://city-feed-quality-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://docs.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A city has to decide where to send a water crew, but each agency sends its data in its own way, and
some of it is wrong. This desk joins pressure sensors, leak calls and work orders into one board by
zone. Data it does not trust stays off the board, with a reason.

**Live demo: [city-feed-quality-desk-demo.tanglement.dev](https://city-feed-quality-desk-demo.tanglement.dev)**

The city, the callers and the figures are invented.

![Zone board with one zone marked Send a crew, and the three agency feeds below it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/city-feed-quality-desk/docs/main.webp)

## Try it

Visitors share one copy of the data, so press **Reset data** first.

1. Press **Receive next hour**. **Harbour East** changes to **Send a crew**: two sensors are low, two people called about a leak, and no work order is open. Five bad rows appear under **Quarantined rows**, each with its reason.
2. Press **Receive next hour** again. The sensor batch now has a renamed column and is held. **Westfield** says **Watch**, and its pressure is marked as old.
3. Press **Approve column mapping (kPa to psi)**. The held readings are converted and loaded, and **Westfield** changes to **Send a crew**.
4. Under **Caller records**, set **Zone** to **Westfield** and press **Show calls**. Names and phone numbers are masked. Set **Role** to **Utility supervisor** and press **Show calls** again to see them in full. The **Access log** lists both views.
5. Press **Show lineage** and open **zone_status** to follow the board back to the raw tables.

## What it does

| Part | What it does |
|---|---|
| Zone board | Pressure, leak calls, open work orders and the advised action for each zone |
| Agency feeds | How old each feed is against a target of 30 minutes, and whether a batch is held |
| Quarantined rows | Rows kept off the board, with zone, hour and reason |
| Caller records | Calls behind a zone, masked by role |
| Access log | Who looked, by role, and whether identities were shown |
| Where the numbers come from | The SQL behind the board and the tables it reads |

## Why it is built this way

- **A batch with changed columns is held whole.** `platform.py` compares the column names with the agreed list before it loads a row, so half a delivery does not slip in. Limit: it checks names, not meaning. We sent kPa values under the old name `psi`, and they were loaded.
- **Bad rows are set aside with a reason.** The dbt models mark duplicates, impossible pressures, unknown zones and unreadable dates, so the agency can be told what to fix. Limit: rows are not repaired. A real leak call for "Harbor E." is set aside for its spelling and does not count for Harbour East.
- **The board changes only when the dbt tests pass.** If one fails, the last good board stays, and the page names the failed test. Limit: the tests look for missing, repeated and unknown values. A wrong but believable number passes.
- **Lineage comes from dbt itself.** The page reads the manifest file written by the last build. Limit: the trail ends at the raw tables.
- **Callers stay masked unless the role may see them.** The server shortens names and phone numbers before it sends them, and logs the view. Limit: the role is a dropdown without a sign-in, so it protects nobody.

![Sensor batch held after a column was renamed, with the button that approves the mapping](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/city-feed-quality-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three sample feeds] --> C{Columns as agreed?}
  C -->|no| H[Batch held for approval]
  H -->|mapping approved| D
  C -->|yes| D[(DuckDB raw tables)]
  D --> T[dbt models and tests]
  T --> Q[Quarantined rows]
  T -->|tests pass| Z[Zone board]
  Z --> A[FastAPI app and page]
  Q --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One static HTML file |
| Data | DuckDB, one file in a temporary folder |
| Models and tests | dbt Core with the DuckDB adapter |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Start in the root of the repository.

```bash
cd projects/city-feed-quality-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cityfeeds.app:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Privacy:** there are no accounts. The database and the access log are shared by visitors and start fresh on restart. The log keeps the last 50 views.
- **Action rule:** two low sensors, under 40 psi, and no open work order mean **Send a crew**. With an open order it is **Crew assigned**. One low sensor or two leak calls mean **Watch**.
- **Limits:** the day has four deliveries, from 08:00 to 11:00. The only mapping that can be approved is the one from kPa to psi.
- **Data:** five zones with two sensors each, and three feeds. A delivery runs 8 dbt models and 10 dbt tests.
- **Tests:** pytest drives the real dbt build: bad rows, the held batch, the replay of held hours, masking, lineage, and a failed data test that leaves the board as it was.
- **Not included:** live agency connections, a message queue, sign-in, and alerts when a feed is late.
