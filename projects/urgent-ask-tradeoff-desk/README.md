# Urgent ask trade-off desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://urgent-ask-tradeoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

The head of a cloud engineering team gets an urgent request and has to answer. The hours sheet
says there is room. This app shows which promised dates would break, who they hang on, and which
trades keep them. Then it writes the note to leadership.

**Live demo: [urgent-ask-tradeoff-desk-demo.tanglement.dev](https://urgent-ask-tradeoff-desk-demo.tanglement.dev)**

All people, teams and work items are invented.

![An urgent request, the answer, and the promised dates it moves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/urgent-ask-tradeoff-desk/docs/screenshot.png)

## Try it

1. Read **Can we say yes?** The department has 314 free hours and the request needs 86. Two promised dates still break, because Identity has 27 free hours and needs 46.
2. Press **Why** next to *Statistical data call to state regulators*. It names the person, the day and the work that is in the way.
3. Press **Find trades that keep the dates**, then **Try this trade** on the first one. A partner takes work in a different project for $2,640, one commitment moves up, and every date holds.
4. Press **Commit this trade**. You get a note in plain words and a CSV of date changes for Azure Boards.
5. Press **Check who the plan leans on**. In the row of the Identity lead, press the week of 18 Jan and then **Away**. Do the same for 25 Jan. Three dates break. Press **Go to the decision** and find trades again: coaching a second approver before the absence, plus a partner, brings all three back.

## Screens

| Screen | What it does |
|---|---|
| Decide | The request, the answer, the trades, and every promised date before and after |
| Team and weeks | Hours per person and week, who may do and approve what, which dates break without each person, and the rules |
| Your backlog | Reads an Azure Boards CSV export, and lets you edit, pause or remove commitments |

## Why it is built this way

- **Hours are booked on people, not on a pool.** Each task takes the free hours of one qualified person, day by day, in priority order. On-call weeks, absences, holidays and release freezes count.
- **Approval is work too.** A second qualified person has to approve each task, and nobody approves their own. With one qualified person in a discipline, nothing ships. A partner can do work but cannot approve it.
- **Every trade is run, not guessed.** The app reruns the whole plan for each change of rank, pause, coaching or partner booking. If no single one keeps every date, it runs pairs. It also shows the obvious answers that fall short, and by how much.
- **A fixed date cannot slip quietly.** The server refuses a plan that misses a fixed date until someone is named who accepts it. It refuses work with no ship date, and a fixed commitment cannot be paused as a trade.

![Trades ranked by the dates they keep, with the answers that fall short](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/urgent-ask-tradeoff-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens, plan kept in the browser] -->|whole plan with each request| A[FastAPI]
  A --> V[Plan checks] --> E[Scheduler: people, days, approvals]
  T[Trade search] --> E
  A --> T
  A --> D[Decision: rules, note, date changes]
  D --> E
  C[Azure Boards CSV] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screens | TypeScript, React 18, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t urgent-ask-tradeoff-desk .
docker run -p 8080:8080 urgent-ask-tradeoff-desk
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** the server keeps nothing. The plan lives in the browser and travels with each request, so visitors cannot see or change each other's work, and a server restart loses nothing.
- **How trades are ranked:** fixed dates kept, then other promises kept (a pause counts as a broken one), then days late, money and coaching hours. Partner bookings over the budget are not offered.
- **Search:** priority order is a rule, not an optimiser. Trades have one or two moves, so a better plan with three can exist. Large plans get a smaller search.
- **Limits:** 12 weeks, 40 items, 120 open tasks and 25 people. The sample holidays are fixed in the data and cannot be edited on screen. A task has one author and is not split.
- **Import:** a feature needs a Target Date, and a task needs Remaining Work, a Parent and an Area Path that names a discipline. Rows that cannot be used are listed with the reason.
- **Tests:** ship dates in the scheduler tests were worked out by hand first. API tests walk the path above, including the absence and the recovery.
- **Not included:** sign-in, a live Azure DevOps connection, and saving plans for a team.
