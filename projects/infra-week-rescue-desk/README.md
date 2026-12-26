# Infra week rescue desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://infra-week-rescue-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

On Monday someone on the systems team is out, or a restore test fails, and Friday's plan breaks.
This app shows the manager which patch and audit dates will be missed, why, and which single
step would save them, while there is still time to act.

**Live demo: [infra-week-rescue-desk-demo.tanglement.dev](https://infra-week-rescue-desk-demo.tanglement.dev)**

The team, its systems and its week are invented.

![Two of eighteen dates break because the network engineer is out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-week-rescue-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Priya is out until Wednesday, and the page reads "2 of 18 dates break this week". She is the only one cleared for network work, and the network window is on Wednesday.
2. Under **Single steps that save a date**, find "Clear Omar for network work" and press **Take this step**. The page turns to "All 18 dates hold this week", and the plan lists who takes over what.
3. Press **The finance restore test failed on Monday**. The steps you took are cleared. Now three dates break. The database patch must wait until the restore is proven and signed off.
4. On the database patch press **Write the request**. You get the text that asks for more time, with the reason and the day it is due.
5. Open **Plan your own week**, change a table and press **Plan my week**. A faulty cell is refused with its table and line.

## What it does

| Part | What it does |
|---|---|
| What happened since Friday? | Somebody is out, a job failed, or a directive set a new date |
| Dates that break, and why | Each slot before the date, and the rule that closes it for each person cleared for the job |
| Single steps that save a date | Steps with what they save, what they break and what they cost you |
| The new plan for the week | People against days and maintenance windows, with the jobs that moved |
| Plan your own week | Three tables to edit or paste from a spreadsheet |

## Why it is built this way

- **A step is offered only after the week was planned again with it.** The app solves the whole week once for each step and shows the ones that lower the loss. The limit: it tries one step at a time, not pairs. After you take one, the rest are tried again.
- **A lost date is a search result, not a guess.** The plan comes from an exact integer programming search. Tests compare it with a program that tries each possible plan on 25 small weeks. The limit: each search stops after two seconds, and the page then says that a better plan may exist.
- **Dates have an order.** One date set by a directive outweighs the other kinds together, and one promised to the assessors outweighs your own. The limit: two dates of the same kind count the same.
- **No patch goes in before the restore is proven.** A job waits for the jobs it names, and two halves of a pair are kept out of the same window. The limit: the app knows only the links written in the table.
- **It moves few jobs.** Among plans that keep the same dates, it prefers the one that leaves people where Friday's plan had them. The limit: doing more of the work this week comes first.

![One step taken, with the new plan and the jobs that moved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/infra-week-rescue-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page: holds the week] --> A[FastAPI]
  A --> T[tables.py: reads pasted tables]
  A --> R[rescue.py: events, reasons, steps]
  R --> P[plan.py: SciPy search]
  C[audit.py: separate rule check] -. tests .-> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Search | SciPy `milp`, NumPy |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/infra-week-rescue-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn weekdesk.main:app --port 8080
```

Then open http://localhost:8080. The API reference is at `/docs`.

## Technical details

- **Privacy:** each request carries the whole week. The server writes nothing to disk and does not keep
  your tables. They stay in the browser tab.
- **Limits:** up to 40 jobs, 12 people and 6 windows. A job must fit in one day or one window, so split longer work. It plans from Monday to Saturday.
- **Hours:** the slider holds back a share of each desk day for incidents. Window hours are not reduced.
- **Extra steps:** a new window is four hours and not on Monday. A vendor day needs two days of notice.
- **Dates:** a job with a due day and no entry under "date set by" counts as your own date.
- **Data:** the sample is three small tables in `src/weekdesk/sample.py`.
- **No model is used.** The reasons and the request text are filled from the plan.
- **Not included:** sign-in, links to a ticket system or a scanner, travel, and rest time after a night window.
