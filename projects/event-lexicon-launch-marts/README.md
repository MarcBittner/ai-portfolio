# A launch report held until the tracking is right

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://event-lexicon-launch-marts-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A mental health benefit adds group sessions, and the product team wants to know how the launch
went. The app sent some sign-up events wrong. This demo finds the faults, holds the launch report
while the data tests fail, and lists what engineers need to change.

**Live demo: [event-lexicon-launch-marts-demo.tanglement.dev](https://event-lexicon-launch-marts-demo.tanglement.dev)**

All members, employers, events and bookings are invented.

![The first release held, with each tracking fault listed by platform](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-lexicon-launch-marts/docs/main.webp)

## Try it

1. Read the red line under **Release 1 (as shipped)**. It says Mixpanel shows 81 sign-ups while the booking service has 122 seats, and the table lists each fault.
2. Once the first result shows, press **Release 2 (tracking fixed)**. The line turns green and the report by employer appears. The smallest employer's sign-up counts read **withheld**.
3. Press **Add requirement** with the values already filled in. It is sent back for the event name and for `support_reason`.
4. Change **Event name** to `group_session_rated` and **Properties** to `session_id, platform`, then press **Add requirement** again. If nobody has added it yet and the list has room, the event joins the lexicon table.
5. Press **Review model** to see four notes on the sample SQL. Below, the old sign-up table disagrees with the booking service on 7 of 14 days.

## What it does

| Part | What it does |
|---|---|
| Check what shipped | Switches between two releases and lists tracking faults by event and platform |
| Launch report from the governed mart | Eligible, viewed, signed up and attended, by employer |
| dbt tests behind it | Each test with pass or fail and a count |
| Event lexicon and tracking requirements | The agreed events, and a form that checks a new one |
| Model review and legacy tables | Each model against naming and testing rules, a check of pasted SQL, and the old table by day |

## Why it is built this way

- **The server sends the report only when the tests pass.** While a test fails, its answer holds no report. Limit: this gate is in the app, and a plain dbt run still builds the report table.
- **Bookings are the count of record.** A test fails when a booked seat has no sign-up event under the agreed name. Limit: it does not look for sign-up events that have no booking.
- **The mart withholds sign-up columns for small groups.** Under 11 sign-ups, the three sign-up and attendance columns are empty. Limit: eligible and viewed counts are still shown, and a small attended count in a larger group is not checked.
- **A new event requirement is checked before it is added.** The name, a list of banned properties and two required properties are checked. Limit: a banned name must match the whole property name, so user_email passes.
- **The app runs the dbt model files without dbt.** To stay small, it runs them and the three test files on DuckDB and writes the unique and not null checks itself. A test compares its failing counts with those from dbt. Limit: that test needs dbt installed.

![The report by employer after the tracking fix, with small counts withheld](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/event-lexicon-launch-marts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  S[Seeded events and bookings] --> D[(DuckDB in memory)]
  M[dbt models and tests] --> D
  L[Event lexicon] --> D
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | DuckDB, with models, tests and the lexicon laid out as a dbt project |
| Reporting | a Looker view and Explore in `looker/` |
| Page | one static HTML file with an inline script |
| Tests | pytest, which also runs the dbt seed, run and test steps |

No AI model is called.

## Run it

Needs Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn launchdesk.api:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** no accounts. Added requirements are held in memory, seen by all visitors, and lost on restart. The lexicon stops at 20 events, and **Reset** restores the first three.
- **Data:** generated from a fixed seed, with four faults in the first release: a wrong name on Android, a missing property and repeated sends on iOS, and typed health text on the web.
- **Definitions:** `/api/context` writes table and column descriptions from `schema.yml` for the certified tables.
- **Tests:** they cover the hold and release of the report, requirement checks, model rules, withheld counts, the Looker view fields and the dbt comparison.
- **Not included:** a real Mixpanel, Iterable, Snowflake or Looker connection, sign in, and storage.
