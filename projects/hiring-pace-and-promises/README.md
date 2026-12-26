# Hiring pace and promised dates

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hiring-pace-and-promises-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A head of engineering has a plan to grow from 24 to 72 people in a year, and customers who were
promised dates. New people need interviews, a buddy and a manager, and that time comes from the
people who owe the promised work. This page shows where the plan breaks, which starts to move,
and what each choice costs.

**Live demo: [hiring-pace-and-promises-demo.tanglement.dev](https://hiring-pace-and-promises-demo.tanglement.dev)**

The teams, seats and dates are invented.

![Three choices for the same hiring plan, with what to do this Monday](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hiring-pace-and-promises/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The card **Plan as written** reaches 72 people, but 13 starts have no buddy and 4 of 4 held dates are missed.
2. Press **Keep the held dates**. The plan now reaches 60 people with the four dates kept. The list below says which seats to open this week and which to leave closed.
3. Press **Show why** beside R-105. The row opens and names the busy buddies, the full manager and the date that would slip.
4. Under **What would let more people start**, find "Partner data feeds" and press **Let this date move**. The 60 becomes 65, and that work ends two weeks late. **Undo** takes it back.
5. Press **Copy note** for a plain text version for the leadership meeting.

## What it does

| Part | What it does |
|---|---|
| Plan as written | Checks the starts as planned and counts the broken rules |
| Keep the held dates | Moves open starts so that the marked dates do not slip further |
| Reach the number | Moves open starts to fit buddies and managers, and lets dates slip |
| Team by team | One row for a start with its buddy, reports against room, and each due date against the forecast |
| What would let more people start | Tries single changes, with the people gained and the cost |
| Your data and rules | Edits starts and rules, or takes your own tables under **Paste your own** |

## Why it is built this way

- **A new start counts as a cost first.** Interviews, a buddy's time and a slow first half year are taken from the team before the start adds anything. The due date row shows the sum beside what a headcount sheet would say. The limit: the rates are starting guesses, the same for each person, and you change them under **Rules**.
- **A buddy has to be awake at the same time.** Two people must share four working hours for the whole twelve weeks, from real time zone data. A pair in San Juan and Anchorage loses an hour in November. The limit: it assumes 9 to 5 local time and ignores the date line.
- **A moved start comes with its reason.** The page puts the start back in its planned week, runs the team again and lists what breaks. The limit: the other starts stay where they are for that test.
- **Signed offers stay put.** The planner moves open seats only, and none sooner than the weeks it takes to hire. The limit: a signed start can still lack a buddy, and the page then says so.
- **The plan is a good one, not a proven best.** The planner tries several orders and manager start weeks, and keeps the best result. On 12 small random teams it matched a search of each combination. Larger teams have no such check.

![A start moved from April to September, with the three reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hiring-pace-and-promises/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI: files and health] --> P[React page]
  P --> S[solver.ts: queue and memory]
  S --> W[Web workers: planner.ts]
  W --> T[team.ts: buddies, managers, forecast]
  P --> T
  P --> L[(Browser storage)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| Planner | TypeScript in web workers, one team at a time |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/hiring-pace-and-promises
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
PYTHONPATH=src python -m uvicorn hiringpace.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the plan stays in your browser. The server only hands out files, and the page's security policy blocks requests to other sites.
- **Forecast:** a team works on its promises in order of due date, week by week. People without a clearance do not count toward cleared work until theirs arrives.
- **Limits on input:** 8 teams, 120 starts, and 24 starts and 12 senior engineers in one team. A wrong row is named by line, and the plan on the page stays as it was.
- **Speed:** the page plans off the main thread, so it stays usable. A large team takes several seconds.
- **Tests:** the rules are tested on cases worked out by hand, and the planner on random teams from a fixed seed.
- **Not included:** salaries and budget, people moving between teams, directors, and unplanned departures. A known last day can be entered.
