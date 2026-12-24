# Campus data integration desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campus-data-integration-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A team that connects colleges' student record systems to a student success platform has to know
which campuses will go live on time, what blocks the others, and who has room to help. This desk
loads each campus's files, rejects bad rows with a reason, checks that the totals add up, and
only then allows go-live.

**Live demo: [campus-data-integration-desk-demo.tanglement.dev](https://campus-data-integration-desk-demo.tanglement.dev)**

The campuses, people and data are invented.

![A blocked campus with its go-live checks and the team's hours](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campus-data-integration-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Harbor Community College** is "Blocked", and its engineer has 66 hours due with 60 available.
2. Press **Harbor Community College**. Under **Engineer**, choose the person with 72 hours available. The overload mark goes away.
3. Press **Northfield State University**, then **Run load**. Two checks fail: **gpa** is not mapped, and half the enrollment rows are rejected.
4. Under **Field mapping** set **gpa** to **CUM_GPA_4PT**. Under **Term codes** set **202680** to **2026FA**. Press **Run load** again. The checks pass, and 33 rows stay rejected.
5. Press **Approve go-live**, then **Status note** for a short update you could send to the campus.

## What it does

| Part | What it does |
|---|---|
| Implementations | Shows each campus with its days to go-live, engineer and status |
| Team capacity | Compares hours due in the next two weeks with the hours each engineer has |
| Go-live check | Six checks on the last load: five show their numbers, one lists the fields that are not mapped |
| Field mapping | Links the campus's own column names to the platform's fields |
| Term codes | Links the campus's term codes to the platform's terms |
| Rejected rows by reason | Counts the rejects, with a CSV file for the campus to fix at source |

## Why it is built this way

- **Rows are accounted for.** Each loaded row is published or rejected with one reason. The published and rejected credit hours must add up to the registrar's total. In the sample, that total is worked out from the same file.
- **A second load does not double the data.** One database function replaces the campus's rows inside one transaction. If it fails, the earlier rows stay.
- **Go-live needs a passing load.** The server refuses it otherwise, and a changed mapping throws the old result away. A wrong mapping can still pass: with the first name taken from the last name column, the checks stayed green.
- **A few bad rows do not stop a campus.** Up to 2% rejects per file pass. Above that, the campus is blocked until the cause is fixed.

![A campus blocked from go-live, with every check and the count of rejected rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campus-data-integration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> F[FastAPI]
  X[Sample campus files] --> P[pandas: mapping and row rules]
  F --> P
  P -->|staged rows with a reason| D[(PostgreSQL)]
  D --> U[Function desk.publish]
  U -->|counts and hours| G[Six checks before go-live]
  G --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Row checks | pandas |
| Database | PostgreSQL through `psycopg`, with one PL/pgSQL function |
| Screen | One HTML page with its script inside, no build step |
| Tests | pytest, with ruff as the linter |

## Run it

Needs Python 3.11 or newer and an empty PostgreSQL database. Starting the app or the tests deletes and rebuilds a schema named `desk` in it. Start in this project's folder.

```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/campus
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m campusdesk
```

Then open http://localhost:8080. The `Dockerfile` builds an image that brings its own database.

## Technical details

- **Rules:** a student row needs an ID, an address that looks like email and a grade average from 0 to 4. An enrollment row needs a known term, an accepted student and valid credit hours.
- **Known gap:** if two term codes are set to the same platform term, a load can stop with a server error instead of a reason. The campus then stays "Not loaded" and go-live stays refused.
- **Status note:** plain text built from the last load. No model writes it, and nothing is sent.
- **State:** visitors share the data. **Reset sample data** or a restart sets it back.
- **Data:** three campuses with their own column names and planted errors, generated from fixed seeds.
- **Tests:** the row rules, and the API against a real PostgreSQL database.
- **Not included:** sign-in, live connections to student systems, scheduled loads, and a history of earlier runs.
