# Which promised date breaks first, and what to change this Monday

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://promise-date-rescue-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

The manager of a small engineering squad promises dates to other departments. Late handovers, support
weeks and days away break those dates, and it often shows too late. This app finds the date that will break,
compares the changes that could save it, shows what each costs the other dates, and names the last day to decide.

**Live demo: [promise-date-rescue-desk-demo.tanglement.dev](https://promise-date-rescue-desk-demo.tanglement.dev)**

The risk monitoring squad, its work, dates and records are invented.

![Three promised dates, one of them at 64%, with the change that saves it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/promise-date-rescue-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The exposure alert has a 64% chance for its date and reads **At risk**.
2. Under **Change this**, read the advice: two people swap a support week. Putting the alert first would cost the replay promise its date. Press **Make this change**. The alert goes to 82%.
3. Under **Something changed this week?**, press **Report the delay**. The Data platform team is now 5 days later and the alert drops to 56%.
4. The advice is new: stop waiting and use the workaround, decided by Wed 20 Jan. Press **Make this change**. All three dates hold again.
5. Under **Note for the stakeholder**, press **Français**, then **Copy the note**.

## Screens

| Screen | What it does |
|---|---|
| Monday review | Chance per promised date, the advice, what holds the date back, the last day each handover may come, the changes compared, the plan as a picture, the note |
| Edit the plan | Work in order, owners, reviewers, days left, handovers, days away, support weeks and the rules |
| Bring your own list | Reads a CSV export of an issue tracker, and saves or opens a whole plan as a file |

## Why it is built this way

- **The chance comes from playing the plan, not from adding up estimates.** Each of 800 runs goes day by day: a person takes the top item that is ready, reviews go first, support duty takes its share. The limit: a run treats the overruns of two items as unrelated, apart from a shared redraw of the history.
- **The spread is the squad's own record.** Overruns come from finished work, lateness from the other team's past handovers. The limit: below 8 finished items or 4 handovers a stated default is used, and the page says so.
- **A change is judged by what it does to the other dates too.** It is refused as advice when a date that held falls below the line. The limit: single changes are tried, and pairs only when no single one is enough.
- **Two last days are worked out.** One is the last day to decide on a change, the other the last day a handover may come. The limit: both assume that nothing else changes until then.
- **It plans work and does not score people.** Overrun is kept for the squad, not by person. Overtime and cancelled leave are not among the changes. The limit: the page does show how many days of work each person has.

![After a late handover, the workaround and the day by which to decide](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/promise-date-rescue-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, plan kept in the browser] -->|plan as JSON| A[FastAPI]
  A --> M[model.py: checks the plan]
  A --> V[advice.py: causes, changes, last days]
  V --> E[engine.py: day by day runs in NumPy]
  V --> W[words.py: English and French]
  A --> I[importer.py: CSV to plan]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Forecast | NumPy |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/promise-date-rescue-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest -q
python -m uvicorn rescuedesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the plan is stored in the visitor's browser. The server gets it with each request, works out the answer and does not store it.
- **Limits:** up to 30 work items, 10 people and 8 promises. Forecasts run one after the other. Public holidays have to be entered as days away.
- **Noise:** the draws are seeded, so the same plan gives the same answer. Gains below 3 points are treated as noise.
- **Tests:** the expected dates in `tests/test_engine.py` and `tests/test_advice.py` for the small plans were worked out by hand.
- **Assumption:** what is finished today can be picked up tomorrow, and a second person reviews each item.
- **Left out:** a live tracker link, sign-in and shared plans.
- **Main choice:** a simulation with the squad's record. The option not taken was a model that writes the advice, because a date needs arithmetic that can be checked.
- **At ten times the size:** store plans in PostgreSQL, run forecasts in workers, and plan each squad by itself with handovers between them.
- **Duties:** names, leave and workload are personal data. In real use keep them in the EU, set a deletion date, and involve staff representatives where the law asks for it.
