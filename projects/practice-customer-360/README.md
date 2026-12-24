# Practice Customer 360

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://practice-customer-360-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

A company that sells software to dental practices keeps each customer in several systems: sales,
billing, payments, accounting, calls, support and the product. This app joins them into one view
per practice, and publishes it only when the yearly revenue adds up to billing.

**Live demo: [practice-customer-360-demo.tanglement.dev](https://practice-customer-360-demo.tanglement.dev)**

All practices, amounts and calls are invented.

![The red banner, with two billing records waiting for a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-customer-360/docs/main.webp)

## Try it

1. Read the red banner. It says the view is not published, because $25,176 of yearly revenue in billing belongs to no practice.
2. Under **Needs a decision**, press **Same practice** on both rows. After the first, $14,388 is still open. After the second, the banner turns green and **Gap** is $0.
3. Under **Practices**, press **Northfield Orthodontics**. You see its contract, billing, payments, usage, support and calls, and the rule that joined each of its six source records.
4. Set **What arrives tonight** to the second option, where payments come in as cents, and press **Run load**. The banner turns red, the last good figures stay, and recovery steps appear.
5. Press **Run recovery** and the view is published again. **Start over** brings the two open matches back.

## What it does

| Part | What it does |
|---|---|
| Needs a decision | Suggests a practice for each billing record the rules could not place |
| Nightly load | Runs a normal night or one of four faulty ones |
| Practices | Lists each practice with revenue, overdue money and what needs attention |
| Where the CRM and billing disagree | Shows both amounts and a likely reason |
| Data tests | Shows the seven tests, their SQL and the rows that failed |
| Metric definitions | Says what each figure means and which column holds it |

## Why it is built this way

- **A similar name is not enough to join two records.** The rules use the customer id, then the email domain, then the exact name with the postcode. A near match is only suggested, and a person decides. There is no button yet to say no to a suggestion.
- **Revenue comes from billing.** The amount typed in the sales system is shown beside it, not added in. The check compares totals, so a person who picks the wrong practice still gets a zero gap.
- **A failed test stops the new figures.** The page keeps the last good ones and shows how to recover. Here the last good load is rebuilt from the normal night's data, not read from a stored copy. A source that is days late gives a warning and still publishes.
- **The app and dbt run the same SQL files.** A test runs a real dbt build on three of the loads and compares the results. It leaves out tests that dbt skips after an earlier failure.

![A faulty load held back, with the recovery steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-customer-360/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  R[Raw tables from seven systems] --> S[Staging]
  S --> I[Match records to practices]
  D[Decisions from the page] --> I
  I --> C[One row per practice]
  C --> T{Seven data tests}
  T -->|pass| P[Published view]
  T -->|fail| L[Last good figures and recovery steps]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One static HTML page, no build step |
| Server | Python 3.12 in the image, FastAPI |
| Data | DuckDB in memory, standing in for the warehouse |
| Models and tests | SQL files in dbt layout, in `src/practice360/warehouse` |
| Tests | pytest, including a real run of dbt with dbt-duckdb |

## Run it

Needs Python 3.12. No database server and no key.

```bash
cd projects/practice-customer-360
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn practice360.app:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in and no database. Your decisions live in the page and go with each request, so visitors do not affect each other.
- **Running dbt files without dbt:** the app fills in `ref()` and `source()` itself and builds the tables in order. It handles only the few dbt features these files use.
- **Yearly revenue:** the monthly amount of active subscriptions times 12. One-time fees and cancelled subscriptions are left out.
- **Needs attention:** a failed payment, an overdue invoice, fewer than 8 sign-in days in 30, or two or more open tickets.
- **Data:** ten practices on a fixed date, 2 March 2026, so the figures do not change from day to day.
- **Tests:** they cover the matching, the revenue check, each faulty load, the late source and the match with dbt.
- **Not included:** real connectors, a cloud warehouse, a schedule, sign-in and access roles.
