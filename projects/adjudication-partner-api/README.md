# Moving case records off an old system while it is still in use

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://adjudication-partner-api-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

An agency that decides travel applications wants to leave an old system that three regional offices still write into.
This app copies the cases across, carries changes between the two while decisions start on the new side,
and says what still blocks switching the old system off. Outside teams read the cases through two API versions.

**Live demo: [adjudication-partner-api-demo.tanglement.dev](https://adjudication-partner-api-demo.tanglement.dev)**

All people and cases are invented. The old system is a set of tables that stands in for three regional nodes.

![The migration page with the old system and the backfill result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/adjudication-partner-api/docs/main.webp)

## Try it

The data is shared by all visitors, so press **Reset** first.

1. Press **Run one batch** three times. It inserts 44, 45 and 30 cases, and one unreadable case goes to quarantine.
2. Press **Adjudicate 10 cases**, **Cause a two-sided edit**, then **Write back**. Ten decisions reach the old system and one is held as a conflict.
3. Press **Check cutover**. It answers false and lists what blocks.
4. Press **Resolve: platform wins**, **Correct quarantined rows at source**, the **Catch up** button under "Can the old system be switched off?", then **Check cutover**. It now answers true.
5. Press **File an application twice with one key**. You see 201, then 200 for the retry, then 409 for a changed body.

## What it does

| Part | What it does |
|---|---|
| The old system | Shows sample rows as the three nodes wrote them |
| Backfill | Copies up to 15 cases per node per click and records where it stopped |
| Old system activity | Edits six cases, catches up from the change log and replays it |
| Decisions and write-back | Approves or refers cases, sends results for copied cases back and settles conflicts |
| Cutover check | Compares row counts and checksums, and lists open items |
| Partner contracts | Version 1 and version 2 lists, retried filing, stale tags and a schema change check |
| Work queue query | Shows the query plan with and without a partial index over 60,000 rows |

## Why it is built this way

- **A newer edit in the old system is not overwritten by write-back.** Each decision remembers the old row's version, and a changed version is held for a person. The limit: any change to that case counts, even one that does not touch the status.
- **A stopped backfill resumes where it was.** The position is saved in the same transaction as the rows. The limit: it walks by case number, so later edits travel through the change log. Settling a conflict looks only at the status, so another edit to that case can be left behind.
- **A retried filing creates one application.** The retry key is a primary key, so two requests with it cannot both insert. The limit: only the first 80 characters of the key are kept, so longer keys sharing them collide.
- **A partner cannot decide from an old copy.** A decision through version 2 has to send the current tag or it is turned away. The limit: the demo page buttons for bulk decisions and two-sided edits do not use this check.

![The cutover check listing what still blocks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/adjudication-partner-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> D[Django: migration and decisions]
  D --> P[(Postgres)]
  O[Old system tables and change log] --> D
  D -->|outbox write-back| O
  T[Partner teams] --> F[Flask API at /partner] --> V[Versioned SQL views] --> P
  F -->|filing and decisions| D
  B -->|contract demo buttons| F
```

## Stack

| Layer | Choice |
|---|---|
| Data and migration | Django with Postgres |
| Partner API | Flask, mounted in the same Gunicorn process |
| Page | One HTML file with its own script |
| Tests | pytest against a real Postgres |

## Run it

Needs Python 3.11 or newer and an empty Postgres database, with a user that may create databases for the tests. Put its address in place of the one below, run from the project folder, then open http://localhost:8080.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export DATABASE_URL=postgresql://user:pass@localhost:5432/adjudication
pytest -q
gunicorn platform_core.wsgi:application --bind 0.0.0.0:8080
```

## Technical details

- **Decision rules:** a case is referred for a stay over 180 days outside category F1, or an age under 18. Age is counted in 365-day years up to 1 December 2026, so it can be off near a birthday. Otherwise the case is approved.
- **Outbox:** a decision on a copied case and its write-back message are saved in one transaction.
- **Contracts:** each version publishes an OpenAPI document. Version 1 sends deprecation and sunset headers. The schema check compares three example changes with version 2 and runs on request.
- **Privacy:** there is no sign-in, so anyone using the demo can change or reset the shared data. Do not enter real personal details.
- **Container:** without `DATABASE_URL` it starts its own throwaway Postgres, and the data is lost on restart.
- **Not included:** authentication, a network between separate nodes, or a front end framework.
