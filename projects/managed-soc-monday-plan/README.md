# Managed SOC Monday plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://managed-soc-monday-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A managed security provider promises hospitals that an analyst picks up each alert within minutes. When
that slips, the reflex is to hire. This app replays last week's alerts against the roster, shows why
alerts were late, and finds the cheapest change that keeps every contract next week.

**Live demo: [managed-soc-monday-plan-demo.tanglement.dev](https://managed-soc-monday-plan-demo.tanglement.dev)**

All clients, alerts and prices are invented.

![The week as rostered: five of nine clients below contract, and an hour with nobody on shift](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-soc-monday-plan/docs/screenshot.png)

## Try it

1. Read the top. In the week of 16 Nov, 5 of 9 clients miss their contracted pick-up time. US clocks went back, the shift in Pune did not move, and 06:00 to 07:00 ET is empty. Press the red hour on Wednesday to see its alerts.
2. Press **Find the cheapest fix**. Three changes appear, each with what breaks without it. Late alerts fall from 179 to 4.
3. Under **Group repeats of a noisy rule**, choose 4 hours instead of 1. The plan is refused: it would hide confirmed incident A-0453.
4. Under **Client by client**, set the contract of Ashcombe Community Hospitals to 99 and press **Find the cheapest fix** again. No plan is ready in time, because it now takes a US night analyst and 8 weeks to hire one. Press **Show that plan in its first possible week**.
5. Press **Reset sample data** to start over.

## What it does

| Part | What it does |
|---|---|
| The plan | Five kinds of change: move a shift, group a noisy rule, add US night cover, hire, hold a cutover |
| Where the late pick-ups fall | Shifts on the Eastern clock and late alerts by hour, coloured by cause |
| Client by client | Recorded last week, next week as rostered, and next week with the plan |
| Against the usual answers | The best single hire and a held cutover, next to the plan |
| Monday note | The decision, its cost and who to call first, ready to copy |
| Your data | Your own alerts, clients and roster, as CSV |

## Why it is built this way

- **Headcount is not coverage.** Some contracts keep patient data in the US, so an analyst abroad may not open those alerts. The replay leaves them waiting until a US analyst is on. The limit: it knows two groups, US-based or not, and no analyst skills.
- **The cheapest plan is found by replaying, not by a formula.** Plans are replayed from the lowest cost up until one passes. The limit: a plan holds at most one change of each kind, and shifts move by one hour.
- **A quieter queue may not hide an attack.** A grouping that would swallow a confirmed incident from the log is refused. The limit: it can only see incidents marked in the week you load.
- **The replay is checked first.** Its late alerts are compared with the recorded pick-up times, and the page says when they are too far apart. The limit: the sample's times come from a similar queue with noise added, so agreement there proves little about your SOC.
- **One good replay is not enough.** The plan is replayed 20 times with alert times and handling times varied. In the sample it holds in 16. The limit: this moves the alerts of one week, it does not invent a new attack.

![The plan found, what each step prevents, and how firm it is](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-soc-monday-plan/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  C[Alerts, clients, roster as CSV] --> P[parse.ts: line by line checks]
  P --> W[plan.ts: money, contracts, causes]
  R[replay.ts: the queue] --> W
  W --> F[find.ts: cheapest plan and stress replays]
  W --> U[React page]
  F --> U
  F --> N[note.ts: Monday note]
  S[FastAPI] -->|built files only| U
```

## Stack

| Layer | Choice |
|---|---|
| Page and planning | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/managed-soc-monday-plan/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn mondayplan.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the planning runs in the browser. The page is served with `connect-src 'none'`, so its scripts may not send requests. Your tables sit in the tab's session storage until you close it.
- **Queue rules:** most severe first, then oldest. A Critical alert interrupts a Medium or Low one. On call answers US-only alerts of severity Critical or High, 10 minutes later.
- **A plan passes** when each client meets its contract, no Critical alert is late, the margin is above your floor, no incident is hidden, and notice periods fit. Costs, notice periods and the floor can be changed on the page.
- **Margin** is fees less analysts, platform cost, service credits and the plan. Overhead is not in it.
- **Limits:** one Monday to Sunday week, at most 5,000 alerts. Each week starts with an empty queue. Containment and quality are not measured.
- **Not included:** a SIEM connection, sign-in, saved plans, named analysts and labour rules.
