# Forecast Hindsight Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://forecast-hindsight-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![C#](https://img.shields.io/badge/C%23-12-512BD4)](https://learn.microsoft.com/dotnet/csharp/)
[![.NET 8](https://img.shields.io/badge/.NET-8-512BD4?logo=dotnet&logoColor=white)](https://dotnet.microsoft.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-PostGIS-4169E1?logo=postgresql&logoColor=white)](https://postgis.net/)
[![Parquet](https://img.shields.io/badge/lake-Parquet-50ABF1)](https://parquet.apache.org/)

A weather forecast is stamped with the hour its model run started, but it arrives hours later. A backtest that forgets
this uses forecasts nobody had yet, and can look better than it will be in use. This app finds those rows, proves
each one, and gives the forecast that was really known.

**Live demo: [forecast-hindsight-check-demo.tanglement.dev](https://forecast-hindsight-check-demo.tanglement.dev)**

The weather, stations, model runs and arrival times are invented.

![A backtest where 10 of 14 rows used a run that had not arrived](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forecast-hindsight-check/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The backtest joins on **Newest run time**: 10 of 14 rows used data nobody had yet. Its error reads 0.99 m/s, but 1.23 with what was known then.
2. Press the row of 3 Mar 09Z, marked **Had not arrived**. You see when each run was released, when it reached the store, and which to use instead.
3. Choose **Run time plus a fixed delay**. With 4 h, one very late run still leaks. The bars show the delays from 0 to 12 h in steps of 30 minutes: the shortest one with no leak is 9 h 30 min, and it ignores a newer run on 13 days.
4. Choose **As known at the decision**. All 14 rows are clean. Then open **Deliveries**, tick **Stop the loader just before its commit** and press **Load** on the 5 Mar run. The load fails and stores nothing. Press **Load** again, then load the corrected 7 Mar run.
5. Go back to **Check a backtest**. What was known has the same fingerprint. Choose **Newest run time**: the same backtest now has 12 bad rows instead of 10.

## Screens

| Screen | What it does |
|---|---|
| Check a backtest | Judges sample rows, or rows you paste as CSV for the sample stations, and offers corrected rows as a download |
| Deliveries | Loads a late run, a corrected run, a run in kelvin and corrected readings, and shows when each run arrived |
| Read one place | The next 36 hours at a station or coordinate, as known at a chosen moment, beside today's archive |

## Why it is built this way

- **Arrival is recorded, not assumed.** The store keeps two times per file: when the source released it and when it arrived here. You choose which clock counts. A release time is trusted unless it lies before the run or in the future.
- **Runs arrive in parts.** Hours 0-18 and 19-48 have their own arrival, so a run can be known for tonight but not for tomorrow. The sample has only these parts.
- **A correction is a new version.** Using the new value for a decision made before it arrived is marked **Corrected later**. If both versions round to the same value, the app cannot tell which one was used.
- **Two kinds of wrong are kept apart.** A row that saw the future is a leak. A row that ignored a newer run is safe, but tests a different system. A run missing from the store is marked **No proof**.
- **A stopped load stays invisible.** The Parquet file is written first and the catalog row commits last. A retry replaces the same file. Until then the unused file stays in the folder.

![After loading the late and the corrected run: 12 leaks instead of 10, and the proof for the corrected row](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/forecast-hindsight-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[ASP.NET Core API]
  D[Delivery files] --> L[Loader: checks, versions] --> P[(Parquet files, one row group per tile)]
  L --> C[(PostgreSQL catalog: run, hours, version, two clocks)]
  C --> G[Delta log]
  A --> R[As-known rule in SQL] --> C
  A -->|one tile per file| P
```

## Stack

| Layer | Choice |
|---|---|
| Service | C#, .NET 8, ASP.NET Core minimal API |
| Catalog | PostgreSQL with PostGIS, through Npgsql |
| Lake | Parquet through Parquet.Net, with a Delta transaction log |
| Screen | HTML, CSS and JavaScript modules, no build step |
| Tests | xUnit against a real PostGIS database |

## Run it

Needs Docker.

```bash
docker build -t forecast-hindsight-check .
docker run -p 8080:8080 forecast-hindsight-check
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in. Pasted rows are checked in memory and not stored. Visitors share the sample data and can reset it.
- **The rule:** `known_part` in `schema.sql` picks the newest run that covers the hour and was known at that moment, in the newest version known then.
- **Cost of a read:** a point read opens one row group and three columns per file.
- **Quality checks:** missing or impossible values, kelvin and wrong release times hold a file back. Four equal readings in a row are left out of the score.
- **Alerting:** `/metrics` gives counts of late and missing run parts and held deliveries in Prometheus text format.
- **Python:** `tools/read_lake.py` asks the same question of the Delta table in `LAKE_DIR`, with the `deltalake` library.
- **Limits:** pasted rows are judged by the arrival times of the sample store, not your own. One model, two variables, the nearest grid cell without interpolation, 500 pasted rows. Everything is rebuilt at start.
- **Not included:** GRIB2 or NetCDF decoding, radar, a scheduler, a message broker, cloud storage.
