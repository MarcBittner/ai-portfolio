# Data Sprint Commitment Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-sprint-commitment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A data team promises work every two weeks, then loses days to pipelines that break at night.
This desk shows its manager what really fits, which breakage to fix first, and whom to tell that a date moves.

**Live demo: [data-sprint-commitment-desk-demo.tanglement.dev](https://data-sprint-commitment-desk-demo.tanglement.dev)**

The team, its files and all amounts are invented.

![The plan: five of seven promises fit if two causes are fixed first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-sprint-commitment-desk/docs/screenshot.png)

## Try it

1. Read the headline: **5 of 7 promises fit, if int_sessions and sync_crm are fixed first.** The bars below compare what was asked with the hours the team has.
2. Under **Where the repair hours really start**, press **Show the nights** beside `int_sessions`. The on-call log blames `mart_partner_leads`. The run shows that table was only waiting: `int_sessions` took 176 minutes instead of 39.
3. In **The plan**, set **Your call** on F1 to **Leave out**. The yellow line says what it costs: P3 and P5 drop out, P4 comes in, and repairs take 40 h instead of 22 h.
4. Press **Reset sample data**, then **Write the message** on P4. You get a note for Marketing with the reason and a new date.
5. Under **Who carries what**, click Ruth's Monday 5 October. Nothing moves. Click her Tuesday too: P5 and P7 drop out and P4 takes their place.

## What it does

| Part | What it does |
|---|---|
| The plan | What to fix, promise, move or leave, who does it, and the reason. You can overrule each line |
| Who carries what | Ten days for each person, with repair hours striped. Click a day to mark someone away |
| Where the repair hours really start | Each root cause, what the log blamed instead, the late deliveries, and the evidence night by night |
| What the plan assumes | Look-ahead, cost of an engineer hour, sprint start, people and skills |
| Use your own files | Takes a dbt manifest, an Airflow task export, an on-call log and closed tickets |

## Why it is built this way

- **Hours are charged to the cause, not the symptom.** The desk walks the dbt graph back from the logged table. It picks the first task that ran out of retries. If none did, it follows the inputs that arrived last and picks the task furthest over its usual time.
- **A fix pays back inside the sprint.** The sprint is played day by day. Repairs come out of each day first, and a finished fix returns those hours from the next day.
- **Everything is weighed in one unit.** A missed date, a late delivery and a repair hour all have a price you can edit. A longer look-ahead gives a fix more credit.
- **Estimates are corrected by history.** Each one is multiplied by the median overrun of closed tickets for that skill.
- **The plan is tested against a bad sprint.** The desk replays it with repairs as high as in the worst recent fortnight and marks what slips. When plans cost nearly the same, it takes the one that loses least that way.

![One night traced from the slow model to the late delivery](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-sprint-commitment-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[dbt manifest, Airflow runs, on-call log, closed tickets] --> I[inputs.py checks each line]
  I --> Q[nights.sql in DuckDB: one row per task and night]
  Q --> C[causes.py: walk the graph to the root]
  C --> P[planner.py: search and day-by-day replay]
  B[Browser holds the sprint] -->|POST /api/plan| P
  P --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic |
| Run history | SQL on in-memory DuckDB |
| Front end | One page of plain JavaScript and CSS, no build step |
| Tests | pytest and Ruff |

## Run it

Needs Docker, or Python 3.11 for the tests.

```bash
docker build -t data-sprint-commitment-desk .
docker run -p 8080:8080 data-sprint-commitment-desk
# tests
pip install -e ".[dev]" && ruff check src tests && pytest -q
```

## Technical details

- **Privacy:** your sprint and files live in your browser tab and are sent with each question. The server does not store them. The page strips a manifest to names, links and deadlines before sending it.
- **Limits on files:** daily loads only, 20,000 rows for each CSV and 4 MB together. Deadlines are read in the same clock as the run times. A wrong file is refused with the line and the reason.
- **Search:** a branch-and-bound search over who does what. A test compares it with trying every owner and every order on 60 random small sprints. A crowded list can stop the search early, and the page says so.
- **Simplifications:** a sprint is two working weeks. Each piece of work has one owner and counts only when finished. Future repairs follow the recent average, shared as in the log.
- **Data:** 42 nights generated from a fixed seed by `make_sample.py`.
- **Not included:** sign-in, saved plans, public holidays, or a live link to Airflow, dbt or a ticket system.
