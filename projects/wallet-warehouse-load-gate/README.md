# Wallet Warehouse Load Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wallet-warehouse-load-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A data team copies casino, betting and lottery wallet money into a reporting warehouse each night.
By morning they must know that it matches the source. This app loads one night, finds what went
wrong, and holds the partner report until it is fixed.

**Live demo: [wallet-warehouse-load-gate-demo.tanglement.dev](https://wallet-warehouse-load-gate-demo.tanglement.dev)**

All transactions, players and properties are invented.

![A night's load with the partner report held by failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-warehouse-load-gate/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Run the load**. The label by the buttons says **Partner report held**, and the four checks find 14 repeated, 9 missing, 6 wrong and 4 unknown-player rows.
2. Under **Every transaction is loaded once**, open **Show rows**, then press **Keep one row per transaction**. The row gap for the casino cage changes from +14 to "matches".
3. Press **Re-extract the missing rows from source**, **Restate amounts from source** and **Hold those rows for review**. The label says **Partner report released**.
4. Press **Run the load again**. The log says it added 0 rows, with 1,996 in the warehouse. The **Partner report** tab now shows the figures and says 4 transactions are held back.
5. Open **Recovery drill**. The wallet ledger misses both targets. Change its **Copy every (min)** from 15 to 5 and press **Run drill**: it meets the data loss target and still misses the restore time.

## Screens

| Screen | What it does |
|---|---|
| Last night's load | Compares source and warehouse for each feed, runs the checks and applies the fixes |
| Partner report | Shows totals for each property and a CSV download, once released |
| Recovery drill | Works out the data lost and the restore time if a server failed at a chosen minute |

## Why it is built this way

- **The server holds the report, not just the page.** The CSV address refuses until the checks pass. Those are four checks: repeated, missing, wrong amount and unknown player. A fault of another kind would not hold it.
- **A second load does not count money twice.** After the first load, rows are added by transaction id, and one that is already there or on hold is skipped. The first load is a plain append, which is how the repeated rows get in and are found.
- **Unknown players are held, not deleted.** Their rows move to a holding table and still count when source and warehouse are compared. Once released, the **Partner report** tab says how many are held and what they are worth. There is no button yet to release them.
- **The check and fix SQL is on the screen.** Each is a short SQL file, and the page shows the same file it runs, with a fix shown while its check fails. The fixes for missing rows and wrong amounts copy the source, so a mistake there would be copied.

![The partner report released after the four fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-warehouse-load-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Source rows] --> L[Landing rows with planted faults]
  L -->|first load, then by id| W[(DuckDB warehouse)]
  W --> C{Four SQL checks}
  S --> C
  C -->|fail| F[A person applies a fix] --> W
  C -->|pass| P[Partner report and CSV]
  F --> H[(Held rows)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Static HTML, CSS and one script file, no build step |
| Server | Python 3.11, FastAPI |
| Data | DuckDB in memory, standing in for the warehouse |
| Checks and fixes | SQL files in `src/walletgate/sql` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. No database server and no key.

```bash
cd projects/wallet-warehouse-load-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn walletgate.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. Visitors share one copy of the data, so someone else may be part way through the steps. **Reset sample data** starts over for everyone.
- **Data:** 2,000 source transactions in five feeds, made from a fixed seed, with four faults planted.
- **Comparing:** for each feed, warehouse rows plus held rows should equal source rows, and the same for the money.
- **Recovery drill:** this is arithmetic on assumed database sizes, restore speeds and copy times. It does not back up or restore anything.
- **Tests:** they cover the held report, each planted fault, the match after the fixes, a repeated load and the drill.
- **Limits:** on the sample data the fixes give the same totals in each of the 24 orders. A restart brings the sample data back.
- **Not included:** links to real databases, a schedule, sign-in and a record of who applied a fix.
