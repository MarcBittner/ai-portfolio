# Data Sprint Commitment Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-sprint-commitment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A data team promises work every two weeks, then loses days to pipelines that break at night.
It shows its manager what still fits, which breakage to fix first, and whom to tell that a date moves.

**Live demo: [data-sprint-commitment-desk-demo.tanglement.dev](https://data-sprint-commitment-desk-demo.tanglement.dev)**

The team, its files and all amounts are invented.

![The main screen: promise 5 of the 7, and fix two causes first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-sprint-commitment-desk/docs/screenshot.png)

## Try it

1. Read the headline: promise 5 of the 7, and fix `int_sessions` and `sync_crm` first.
2. Press **Show what keeps breaking**. The on-call log blames `mart_partner_leads`. The last night shows that table was only waiting: `int_sessions` took 176 minutes instead of 39.
3. In **The plan**, set **Your call** on F1 to **Leave out**. The yellow note says what it costs: P3 and P5 drop out, P4 comes in, and repairs take 40 h instead of 22 h.
4. Press **Reset sample data**, then **Write the message** on P4. You get a note with the reason and a new date.
5. Under **Who carries what**, click Ruth's Monday, October 5. The same work stays in the plan. Click her Tuesday too: P5 and P7 drop out and P4 takes their place.

## What it does

| Part | What it does |
|---|---|
| The plan | What to fix, promise or move, who does it, and why. You can overrule each line |
| Who carries what | Ten days for each person, repair hours striped. Click a day to mark someone away |
| Where the repair hours really start | Each root cause, what the log blamed instead, the late deliveries, and the evidence night by night |
| What the plan assumes | How long a fix's savings count, cost of an engineer hour, sprint start, people and skills |
| Use your own files | Takes a dbt manifest, an Airflow task export, an on-call log and closed tickets |

## Why it is built this way

- **Hours are charged to the cause, not the symptom.** The desk walks the dbt graph back from the logged table to the first task that ran out of retries. If none did, it follows the inputs that arrived last to the task furthest over its usual time. Limit: hours the runs cannot explain stay listed as not explained.
- **A fix pays back inside the sprint.** Repairs come out of each day first, and a finished fix returns its share of them from the next day. Limit: how much trouble a fix removes is your estimate.
- **Everything is weighed in one unit.** A missed date, a late delivery and a repair hour each have a price. Limit: two are your own figures, one comes from the manifest, and the advice is only as good as they are.
- **Estimates are corrected by history.** Each one is multiplied by the median overrun of closed tickets for that skill. Limit: with fewer than three tickets for a skill it uses the whole list.
- **The plan is tested against a bad sprint.** The desk replays it with repairs as high as in the worst recent two weeks and marks what slips. Limit: this needs four weeks of runs.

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
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/data-sprint-commitment-desk
docker build -t data-sprint-commitment-desk .
docker run -d -p 8080:8080 data-sprint-commitment-desk
# the app is now on http://localhost:8080; the tests need no container
pip install -e ".[dev]"
python -m ruff check src tests
python -m pytest -q
```

## Technical details

- **Privacy:** your sprint and files live in your browser tab, and are sent with each question. The server does not store them. The page strips a manifest to names, links and deadlines before sending it.
- **Limits on files:** daily loads only, 20,000 rows for each CSV and 4 MB together. Deadlines are read in the same clock as the run times. Hours logged outside the run history are not counted. A wrong file is refused with the line and the reason.
- **Search:** a branch-and-bound search over who does what. A test compares it with trying every owner and every order on 60 random small sprints. A crowded list stops the search early, and the page says so.
- **Simplifications:** a sprint is two working weeks. Each piece of work has one owner and counts only when finished. Future repairs follow the recent average.
- **Data:** 42 nights generated from a fixed seed by `make_sample.py`.
- **Not included:** sign-in, saved plans, public holidays, or live links to Airflow, dbt or tickets.
