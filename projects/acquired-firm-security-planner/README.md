# Acquired firm security planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://acquired-firm-security-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A group that buys accounting firms must bring each new one up to the same security floor. The team
is small, and once tax season starts nobody may change how staff sign in. This page works out which
firm gets the hours first, which one cannot make it, and what would change that.

**Live demo: [acquired-firm-security-planner-demo.tanglement.dev](https://acquired-firm-security-planner-demo.tanglement.dev)**

The firms, dates and hours are invented.

![The plan in closing order, with four firms below the floor](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/acquired-firm-security-planner/docs/screenshot.png)

## Try it

1. Read the first line. Worked in the order the deals closed, 4 of 6 firms go through busy season below the security floor, with 28,400 client files.
2. Press **Find the best order**. One firm stays below, with 8,300 files. The page names the price: two promised connections move from 29 January to spring, and five firms have no week to spare.
3. Under **What if a rollout fails?** keep Fennimore Bay Tax and "MFA for all staff", and press **Fail the first try**. Now 22,900 files are below the floor.
4. Press **Find the best order** again. The advice changes: it gives up the smallest firm and saves the largest, which leaves 10,400 files.
5. Under **What would change this**, press **Use this** beside the extra Identity hours. The small firm is safe again, for $10,560. The **Note for your manager** lists what the plan counts on.

## What it does

| Part | What it does |
|---|---|
| Who gets the hours, week by week | Each firm's steps by week, its busy season, and the hours used in each skill. The arrows change the order by hand |
| What if a rollout fails? | Plans a step with a failed first try and a rollback |
| What would change this | Extra hours, a later freeze or a closing condition, each worked out as a whole new plan |
| Work for the week | Who does what this week |
| Note for your manager | The order, what the plan counts on, the risk somebody has to accept, and the dates that move |
| Paste your own list of firms | Reads your firms from CSV or a spreadsheet, and names the faulty line |

## Why it is built this way

- **Client files decide, not closing dates.** The best order leaves the fewest files at firms below the floor in busy season, then the fewest file-weeks below it, then the fewest late connections. The limit: a file counts the same at each firm, and other risks are not weighed.
- **Up to seven firms, the page tries each order.** Six firms make 720 orders. With more, it moves firms up and down from four starting orders, and the page says the search was not complete.
- **A freeze is a wall, not a delay.** A step that touches staff stops for the season and goes on in the first free week. The limit: a week with one frozen working day counts as frozen.
- **It separates "too few hours" from "too little time".** The page plans a firm alone with plenty of hours. If it still misses the date, more hours are not offered for it. The limit: extra help is tried up to 40 hours a week in each skill, in blocks of 8, and only while at most seven firms can still make it.
- **A failed try costs hours and a week.** The work is done twice, and the second try starts the week after. The limit: one failure for each step.

![The new plan after the rollout at the largest firm failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/acquired-firm-security-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[list.ts: pasted firms] --> P[React page]
  P --> K[worker.ts: search beside the page]
  K --> E[engine.ts: weeks, orders, remedies]
  P --> E
  E --> W[words.ts: reasons and note]
  W --> P
  F[FastAPI] -->|built files, /health| P
```

## Stack

| Layer | Choice |
|---|---|
| Page and planner | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn. It serves the built page |
| Tests | Vitest for the planner and the list, pytest for the server, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/acquired-firm-security-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
uvicorn firmplanner.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the plan is worked out in the browser. The server has no address that takes your list. The tab keeps your last valid plan.
- **Steps:** seven steps in three skills. A step starts in the week after the steps it needs. You can change the hours, the floor, and what may go on in busy season. What each step needs first is fixed.
- **Priority:** in each week the top firm takes the hours it can use, then the next. Other ways to split hours are not searched.
- **Limits:** 14 firms, 80 weeks, one busy season for each firm. The sample hours are a starting point, not measured on real rollouts.
- **Tests:** the planner is checked against small cases worked out by hand.
- **Not included:** sign-in, saved plans, ticket or identity systems.
