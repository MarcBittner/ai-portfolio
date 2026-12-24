# Data platform migration check for a ticketed attraction

[![Live demo](https://img.shields.io/badge/live-demo-brightgreen)](https://admissions-lakehouse-reconcile-demo.tanglement.dev)
[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![license](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![DuckDB](https://img.shields.io/badge/DuckDB-SQL-fff000)

An attraction moves its ticket and till data to a new data platform. Finance needs to know the copy is right, that last night's load really arrived, and that attendance and per cap (spend per guest) mean the same thing in each report. This app shows all three.

**Live: https://admissions-lakehouse-reconcile-demo.tanglement.dev**

All data is invented: four sites, October and November 2026.

![Migration check with six parts that differ and the rows behind one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/admissions-lakehouse-reconcile/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says six parts of the new copy do not match.
2. In the row **Point-of-sale lines, Pier, 2026-10**, press **Show rows**. Lines copied twice on 17 October appear under **New only**.
3. Press **Reload the parts that differ**. The page says reporting can switch.
4. Open **2. Nightly load**. Press **Open the next trading day**, set **Source fault** to **point of sale returns nothing** and press **Run nightly load**. The run shows **Failed**, an alert appears and both sources are one day behind. Set the fault to **none** and run again.
5. Open **3. Attendance and per cap** and choose a month under **Month**. The view that defines the numbers is printed below the table.

## Screens

| Screen | What it does |
| --- | --- |
| 1. Migration check | Compares old and new row counts, distinct keys and money totals by table, site and month, shows the rows behind a gap and reloads those parts |
| 2. Nightly load | Runs an incremental load, shows each pipeline activity, freshness, watermarks and alerts, with two source faults to try |
| 3. Attendance and per cap | Attendance, admissions revenue, in-venue sales and per cap by site and month |

## Why it is built this way

- **A migration is checked by site and month, so a gap points at a place.** It compares counts and sums, so two errors inside one part that cancel out would pass.
- **A load that finishes with no rows for the day is a failure.** The check asks whether each source has rows for the run date, so a partly loaded day would still pass it.
- **The watermark moves in the same transaction as the data.** A failed run rolls back and the next run picks up the same rows. The watermark is a row version, so a deleted source row is not noticed.
- **A refund updates the ticket instead of adding a second one.** `MERGE` keys on the ticket id and keeps the highest row version.
- **Per cap has one definition.** It lives in the view `gold.site_month`: food, retail and photo sales divided by guests, without ticket money.

![Nightly load after the till export came back empty](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/admissions-lakehouse-reconcile/docs/screenshot-load.png)

## Architecture

```mermaid
flowchart LR
  T[Ticketing] --> B[Bronze: raw copies]
  P[Point of sale] --> B
  B -->|MERGE| S[Silver: one row per key]
  S --> C{Rows for the day?}
  C -->|no| A[Alert, roll back]
  C -->|yes| G[Gold: star schema]
  G --> V[View: site_month]
  S --> M[Old and new copy compared]
```

## Stack

| Part | Choice |
| --- | --- |
| Language | Python 3.11 and SQL |
| Database | DuckDB, in memory: CTEs, window functions, `MERGE`, `EXCEPT ALL` |
| Pipeline | [A JSON definition](src/adm_lake/pipeline/pl_nightly_load.json) in the shape of an Azure Data Factory pipeline, read by a small local runner |
| Web | FastAPI and one page of HTML and JavaScript |

## Run it

Needs Docker. Then open http://localhost:8080.

```sh
docker build -t admissions-lakehouse-reconcile . && docker run -p 8080:8080 admissions-lakehouse-reconcile
```

## Technical details

- Layout: `bronze`, `silver` and `gold` schemas. Gold holds `dim_site`, `dim_date`, `fact_admission` (site and day) and `fact_sale` (site, day and category).
- Nothing here runs on Azure. In Azure the pipeline would run in Data Factory, the SQL would be T-SQL and a Power BI semantic model would sit on the gold tables. None of that is included.
- The three copy faults are planted on purpose: a missing day, money rounded to whole numbers and a day copied twice.
- Alerts are recorded on the screen. No email or message is sent.
- Data resets on restart and is shared by all visitors. There is no sign-in and no schedule.
- Tests (pytest, run in CI): each planted fault and its reload, incremental load, refunds, repeat run, both source faults, and per cap checked against the silver rows.
