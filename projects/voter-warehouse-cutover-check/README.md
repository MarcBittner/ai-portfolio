# Voter Warehouse Cutover Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voter-warehouse-cutover-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A field organization is moving its records of door knocks, calls and texts to a new data warehouse.
This app checks, before the switch, that no contact was lost, that partners cannot see phone
numbers, and that a report query stays within budget.

**Live demo: [voter-warehouse-cutover-check.demo.tanglement.ai](https://voter-warehouse-cutover-check.demo.tanglement.ai)**

All voters and contacts are invented.

![Three failing checks before the warehouse switch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voter-warehouse-cutover-check/docs/main.webp)

## Try it

1. Open the page. All three checks are blocked and **Cut over** is disabled.
2. Press **Trace row**. The box already holds a lost contact, and the new table reads as missing it.
3. Press **Dedupe on attempt ID**. The first check passes with no rows missing, and the traced row is back.
4. Press **Mask phone and email**, then **Partition by day**. Phone numbers read hidden, and the report estimate drops from 1,646 MB to 99 MB.
5. Press **Cut over** to see a record with the row count and a fingerprint of the evidence. **Start over** resets.

## What it does

The page is a single screen.

- **Three checks:** every row arrived, partners cannot read contact details, and the report query fits its budget.
- **Fixes:** a button on each failing check switches to the corrected version.
- **Row trace:** follows one contact attempt from the landed file to the new table.
- **Cutover record:** shown when you press **Cut over** after the checks pass.

## Why it is built this way

- **Totals are not enough.** The old and new tables are compared on row counts and on five fields of each row. The first loader dropped a second try on the same voter, channel and day.
- **The access check reads the view.** It counts readable phone numbers and emails in the view meant for the partner role. SQLite has no roles, so no real permission is tested.
- **The server checks before cutover.** A cutover request is refused while a check fails for the fixes it names. The page sends that list, and the server does not remember it.
- **Some settings live in one file.** The app and the Terraform both read `policy.json`. The SQL views and a Dataform file repeat parts of it by hand.

![All checks passing with the cutover record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voter-warehouse-cutover-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> C[Three checks]
  C --> D[(SQLite: old, landed, new)]
  P[policy.json] --> C
  P --> T[Terraform for BigQuery, not applied]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | SQLite in memory, standing in for both warehouses |
| Infrastructure | Terraform and Dataform files, not applied or run |
| Page | One static HTML file with a plain script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voter-warehouse-cutover-check
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn cutover.app:app --port 8080
```

## Technical details

- **Data:** 4,000 invented voters and 120 days of contact attempts, built from a fixed seed. One day's file is delivered twice.
- **Cost estimate:** rows the query reads, times 34 bytes, with the sample scaled up 1,000 times. It is not a BigQuery bill.
- **Infrastructure:** `infra/main.tf` describes datasets, tables, a policy tag and access for dev, staging and prod. `definitions/` holds Dataform files for the load.
- **Privacy:** there is no sign-in and nothing is stored between requests. No model is used.
- **Not included:** no cloud connection, real data or stored history of cutovers.
