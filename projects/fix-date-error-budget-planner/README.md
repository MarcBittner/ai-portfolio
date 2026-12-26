# Fix dates against the error budget

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fix-date-error-budget-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A reliability team runs systems for several clients. Security fixes have contract dates, but each fix also uses up
allowed downtime, a change window and an engineer who has access. This app plans the next two weeks and tests what the
manager could ask for when a date does not fit.

**Live demo: [fix-date-error-budget-planner-demo.tanglement.dev](https://fix-date-error-budget-planner-demo.tanglement.dev)**

All clients, engineers, fixes and outages are invented.

![Three fixes that will miss their dates, with the steps that would save each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fix-date-error-budget-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The page says that 3 of 9 dates will be missed. Under **VPN gateway: patch for a flaw in active use** you see why: it needs 14 minutes, and 5.3 are left on each of its two change days.
2. Open **Day by day, and what does not help**. Using the reserve or giving more people access was tested and fails. An old outage stops counting on Saturday, so only the weekend works.
3. Press the first button, **Open an extra window on**. The fix makes its date, and 2 of 9 remain.
4. Under **Something broke?** keep Grants intake and 4 minutes and press **Log outage**. The kernel update loses its place, and a smaller promised change takes it.
5. On the kernel update's card press **Use the reserve for Grants intake**. The kernel update is back. The promised change misses its date, and the page says that no step saves it. **Undo** takes a step back.

## What it does

| Part | What it does |
|---|---|
| Dates that will be missed | Each fix with its reason and the steps that would save it |
| Something broke? | Takes an outage off a client's budget and plans again |
| The plan, day by day | Two weeks for each client: windows, notice, freezes, changes and budget left |
| Who has hours left | Planned hours against each engineer's hours |
| What to tell each client | A note to copy, with dates, downtime and what stands in the way, without staff names |
| Your own week | Edit clients, engineers, outages and rules, or paste a list of changes |

## Why it is built this way

- **The budget is a moving window.** Downtime counts for 28 days and then drops out, so waiting can make room. Planned work uses what is left after outages and a reserve. The limit: outages are typed in, not read from a monitoring system.
- **The whole plan is solved at once.** SciPy's solver places the changes so that the fewest points are lost for missed dates. You can edit the points on the **Rules** tab. The limit: the solver stops after 4 seconds, and the page then says that a better plan may exist.
- **A step is offered only after it was tried.** Each step is tested on a copy of the week. Those that save the date are offered, with a warning if another date is lost. When no single step works, one more calculation tells whether a mix could, and then pairs are tried. The limit: the search stops after about 6 seconds and says so, and it does not list mixes of three or more.
- **A second routine checks the plan.** It reads windows, access, hours and budget without it. A broken rule is shown at the top of the page. The limit: both share the calendar and budget functions.

![An outage changes the plan, and the reserve wins back the kernel update](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fix-date-error-budget-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the week] -->|whole week| A[FastAPI]
  A --> P[plan.py: solve, check, explain]
  A --> O[options.py: try each step]
  O --> P
  P --> M[model.py: dates and budget]
  P --> S[SciPy milp]
  A --> N[notes.py: client notes]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Planning | SciPy `milp`, NumPy |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/fix-date-error-budget-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn fixplan.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the week lives in your browser and goes to the server only to be planned. It keeps no copy, so visitors do not see each other and a restart of the server does not lose your week.
- **Limits:** up to 10 clients, 12 engineers, 40 changes and 100 outages. A pasted list with a wrong row is refused, and the line is named.
- **Rules of the model:** a change takes one engineer and one day. An engineer works for one client a day. Changes that share a restart cost only the longest one.
- **Dates:** the sample starts on the coming Monday. The days allowed for each kind of fix are sample values. Edit them under **Rules**.
- **Tests:** expected values worked out by hand, and 12 random small weeks are compared with a full search.
- **Not included:** sign-in, sending the notes, and links to scanners or ticketing.
