# Platform Run and Change Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-run-change-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the executive who answers for an enterprise platform and gave dates for the quarter. Support work
often hides in enhancement budgets, so the dates look safe until they slip. This page sorts the hours,
shows which dates still hold, and compares what to stop or buy.

**Live demo: [platform-run-change-planner-demo.tanglement.dev](https://platform-run-change-planner-demo.tanglement.dev)**

The home care provider, its team, its work and its time entries are invented.

![The announced dates: on paper, with the hours sorted, and in the replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-run-change-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. On paper, 8 of 8 dates hold. Press **Sort the hours by ticket**: 952 hours charged to enhancements were run work, and 3 of 8 dates hold.
2. Press **Replay last quarter**. The same run work comes again, week by week. P-21, a state deadline, does not land this quarter.
3. Press **Find a way out**. Nothing works inside the limit of $20,000. Press **Raise the limit to** $39,600. The advice is one more Integration contractor for 24 hours a week. The 7 new dates hold in the replay, and P-28 is left out with the reason.
4. Set **Set aside run hours for** to **an average week**. The advice gets cheaper, but P-23 would miss its new date in the replay. Set it back to 11 of 13 weeks.
5. Press **Go to the decision note**, then **Sign this decision**. Change the plan later, and the page lists the dates that moved since you signed.

## Screens

| Screen | What it does |
|---|---|
| Promises | The announced dates on paper, with the hours sorted, and in the replay |
| Two books | Run and change cost against each budget, the rule for each ticket type, and the lines that moved |
| Ways out | What to stop or buy, the cost for each budget, the new dates and the reason for each |
| Quarter plan | Hours for each skill and week, for the plan and for the replay |
| Decision note | The text for the executive team, to sign, copy or download as dates |
| Your data | Your own people, work and time log, pasted or opened as CSV |

## Why it is built this way

- **The ticket decides the book, not the charge code.** Incidents, requests, updates and security fixes are run work. A fix belongs to its item for 4 weeks after go-live, then to run. You can change each rule. A ticket with a wrong type is sorted wrongly.
- **Run hours come first.** The plan sets aside enough for 11 of the last 13 weeks, for each skill. Enhancements share what is left. It treats people with the same skill as equal.
- **Each way out is tested against last quarter.** The replay takes the real run hours week by week and carries over what did not fit. It knows one quarter only, so a worse one would still move dates.
- **A dearer way out must be clearly better.** The weekly values are estimates, so more money is advised only when it brings more than 5% on top.
- **A late date has a price.** For an item the tool put later than announced, the page tries it first and names what would slip and the value lost.

![The ways out after the limit was raised, with the advice and the new dates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-run-change-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[People, work and time log] --> C[Table checks]
  C --> S[Sort hours by ticket]
  S --> R[Run hours to set aside]
  R --> P[Plan for each way out]
  S --> Q[Replay of last quarter]
  P --> Q --> A[Advice and note]
  F[FastAPI] -->|built page| B[Browser runs all of the above]
```

## Stack

| Layer | Choice |
|---|---|
| Page and planning | TypeScript, React, built with Vite |
| Server | Python, FastAPI and uvicorn, for the page and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker, or Node 22 and Python 3.11 for the tests.

```bash
docker build -t platform-run-change-planner .
docker run -p 8080:8080 platform-run-change-planner

# tests
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** tables, settings and the signed note stay in the browser's local storage. The server takes no data.
- **Order of work:** items that must land go first, then those you keep. For up to 7 others the page tries every order and takes the one with the most value in 12 months. Above that it improves an order by swapping pairs, which can miss the best one.
- **Hours:** an item cannot take more hours a week than its shortest duration allows, waits for the item it depends on, and does not go live in a closed week.
- **Money:** a bought hour is charged to run while run work is short, otherwise to change.
- **Limits:** 40 people, 40 items, 5,000 time entries of at most 26 weeks. The plan covers 13 weeks. Leave is not planned.
- **Data:** `web/scripts/make-sample.mjs` writes the sample. The tests check its totals and also run 150 random teams through the plan.
- **Not included:** sign-in, a shared workspace, a link to a ticket system.
