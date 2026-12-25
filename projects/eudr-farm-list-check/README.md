# Coffee farm lists checked for forest loss

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eudr-farm-list-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Buyers who sell coffee into the EU have to show where it grew and that the land was not cleared
after 31 December 2020. The farm lists they receive are messy. This app checks a list, says which
farms are ready, which rows need fixing and which touch forest loss, and shows why.

**Live demo: [eudr-farm-list-check-demo.tanglement.dev](https://eudr-farm-list-check-demo.tanglement.dev)**

Farms and forest loss data are invented.

![The sample list with verdict counts and one farm traced on a drawing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eudr-farm-list-check/docs/main.webp)

## Try it

1. On a fresh page, press **Load sample list**. You see 9 **Ready**, 7 **Needs fixing** and 2 **Forest loss flag**, and farm F-003 is traced, with a drawing of its plot and each check.
2. Press **Trace** on F-007. The row arrived with latitude and longitude swapped. The app put them back and says so.
3. Press **Trace** on F-016, then set **Rules** to **Draft update (invented, stricter)**. F-016 moves from ready to a forest loss flag, and the counts become 8, 7 and 3.
4. Press **Download results CSV**. It has one record per farm with the verdict and what to fix.
5. Press **Compare query plans** to run the forest loss query with and without its spatial index.

## What it does

| Part | What it does |
|---|---|
| Results list | Each farm's verdict, what is wrong and what was changed on intake |
| Trace one farm | On the sample list, a drawing with nearby forest loss, the eight checks and the row's fields |
| Rules | Switches between the current rules and an invented stricter draft, and marks farms whose verdict differs |
| Check your own farm list | Paste a CSV with the columns farmer_ref, country, area_ha, latitude, longitude and polygon |
| Compare query plans | Times the forest loss query and shows the scan used and pages read |

The eight checks are: row can be read, shape is valid, inside the stated country, coordinate precision, polygon for large plots, declared area, overlap, and forest loss.

## Why it is built this way

- **The verdicts are decided inside the database.** The page and the CSV read results stored by one PL/pgSQL function. Limit: the raw text is parsed and repaired in Python first.
- **Rule numbers are rows in a table.** A stored list has results under both rule sets, so you can see which farms change. Limit: the two sets are written in the code, and no screen edits them.
- **Three coordinate repairs are noted on the row.** Comma decimals, swapped latitude and longitude, and an open polygon ring are fixed and listed as the row is read. A row stops at its first read error, skipping later repairs. A swap is undone only when every point then falls inside the stated country. Limit: trimmed spaces, an upper-cased country code and a shortened farmer reference are not listed.
- **Forest loss is checked on a circle around a point.** The circle has the declared area, so forest loss near the point counts. The country check uses the bare point. The draft rules widen it. Limit: a real plot is rarely round, and under the current rules a point with no area is drawn as one hectare.

![A farm moved to a forest loss flag under the draft rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eudr-farm-list-check/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> F[Flask app]
  F --> P[Parse and repair rows]
  P --> D[(PostgreSQL with PostGIS)]
  D --> C[check_farm_list function] --> D
  F --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, Flask, Gunicorn, psycopg |
| Database | PostgreSQL 15 with PostGIS in the Docker image |
| Page | HTML, CSS and one script file |
| Tests | pytest against a real PostGIS database |

No AI model is called.

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database with PostGIS. The tests and `python -m farmcheck.db` drop and rebuild the app's tables.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://USER@localhost:5432/farmcheck
pytest -q
python -m farmcheck.db
gunicorn --bind=127.0.0.1:8080 farmcheck.app:app
```

With Docker, `docker build -t farmcheck .` and then `docker run -p 8080:8080 farmcheck` start the app with its own database.

## Technical details

- **Shared demo:** there is no sign in. Anyone can read a pasted list by its number, so paste invented data only. The 20 newest pasted lists are kept.
- **Crossed polygons:** some make an upload fail, or stop the trace of farms nearby.
- **Limits:** 200 farms per list and a request of about 200 KB. Country codes are CO, HN, ET and PE, and a country is a rectangle, not its real border.
- **Verdict order:** a forest loss flag outranks a fix, and a fix outranks ready.
- **Data:** about 30,000 invented detections with a GiST index. The tables are rebuilt each time the app starts through its start script.
- **Tests:** they cover the intake repairs, sample verdicts, the rule change, the export, the query plan and refused input. They are skipped without `DATABASE_URL`, except the intake ones.
- **Not included:** satellite data, a deforestation model and country borders. The rules are a small subset of the regulation.
