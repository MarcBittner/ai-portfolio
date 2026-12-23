# wallet-warehouse-load-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://wallet-warehouse-load-gate-demo.tanglement.dev

![nightly load screen with four failed checks](docs/screenshot.png)

A data team that moves cashless wallet money into a warehouse has to know, every morning, that it matches what the casino floor, the apps and the lottery recorded. This demo loads one night of transactions, finds what went wrong, and holds the partner report until it is right. It also asks whether each database could be recovered in time. All data is invented.

## Try it

1. Press **Run the load**. The header reads **Partner report held** and four checks show what they found.
2. On *Every transaction is loaded once*, open **Show rows**, then press **Keep one row per transaction**. The casino cage row gap becomes *matches*.
3. Press **Re-extract the missing rows from source**, **Restate amounts from source** and **Hold those rows for review**. The header reads **Partner report released**.
4. Press **Run the load again**. The log says it added 0 rows.
5. Open **Recovery drill**. The wallet ledger misses its data loss target. Change its **Copy every (min)** box from 15 to 5 and press **Run drill**. It now meets that target, and still misses the restore time target: more frequent log copies do not make a restore faster.

To start over, press **Reset sample data**. Visitors share one copy of the data.

## Why it is built this way

- The report is blocked by the server, not just hidden. A late report can be explained; a wrong settlement figure is much harder to take back.
- Each check and each fix is a short SQL file, shown on screen, so an analyst can read exactly what was tested and changed.
- Loads after the first are keyed on transaction id. Running a job twice after a timeout must not count money twice.
- Rows with an unknown player are held, not deleted. They still count in the reconciliation, so no money disappears.

## Technical details

- Python 3.11 and FastAPI, with DuckDB SQL standing in for the warehouse. Plain HTML and JavaScript for the screen. API docs at `/docs`.
- The source, landing, warehouse, held and player tables live in memory and are rebuilt from a fixed seed on restart or reset.
- The recovery drill is arithmetic over assumed database sizes, restore speeds and copy intervals. It does not back up or restore anything.
- Tests cover the held report, each planted fault, reconciliation after the fixes, a repeated load and the drill's limits.
- Not included: SQL Server, Snowflake or MongoDB connections, T-SQL, scheduling, sign-in.

```sh
docker build -t wallet-warehouse-load-gate . && docker run -p 8080:8080 wallet-warehouse-load-gate
```
