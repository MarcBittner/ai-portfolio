# Alert promise quarter planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://alert-promise-quarter-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An emergency notification service must warn people within minutes, also when a provider is down or
one storm hits many customers. Its head of engineering has one team for that work and for the features
Sales has promised. This app shows what a quarter's plan does to both, and what to say no to.

**Live demo: [alert-promise-quarter-planner-demo.tanglement.dev](https://alert-promise-quarter-planner-demo.tanglement.dev)**

The service, its customers, team and amounts are invented.

![The draft breaks the alert promise on four of five days](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-promise-quarter-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The draft Sales asked for brings $1,170k and buys more text throughput. The page reads "The alert promise breaks on 4 of 5 modeled days", with the cause for each day.
2. Press **Use the best plan**. The promise holds on all modeled days, and revenue in the plan falls to $660k. The table **Why this platform work, and not just the cheapest piece** shows that text throughput saves no day alone, and is needed all the same.
3. Under **What if?** press **Emeka, cloud engineer, leaves**. The plan is now 3 cloud weeks too large. Press **Use the best plan** again: a signed contract drops out.
4. Read **One more person: what it brings back this quarter**. A cloud hire is listed first and marked "keeps a signed contract".
5. Press **Write the board note** for the text with what is done, what is not, and what is left to decide.

## What it does

| Part | What it does |
|---|---|
| How long an alert takes, day by day | Time to reach 90% of people on five days, the cause of a miss, and a chart of the chosen day |
| What the team works on this quarter | Tick work on and off, with weeks used per skill |
| Why this platform work, and not just the cheapest piece | What each piece saves alone, and what breaks without it |
| One more person: what it brings back this quarter | The plan again with a contractor or a hire in each skill |
| What to tell the board | A note filled from the plan on the page |
| Plan your own quarter | Three tables to edit or paste from a spreadsheet |

## Why it is built this way

- **Delivery is played through, not scored.** Each day runs second by second: find the recipients, wait behind routine messages, send texts, pushes and calls. A person counts once, by the first channel. The limit: steady speeds and independent channels, no retries.
- **The best plan is the best of the full set.** The app compares each combination of the work, 4,096 in the sample. The limit: 16 pieces of work, 8 of them with an effect on the platform.
- **Lives come before contracts, and contracts before revenue.** The plan first breaks the promise on the fewest days, then keeps the most signed contracts, then brings the most revenue less cost. The limit: this order is fixed.
- **A cause is worked out, not guessed.** The app takes the day's trouble or one step away, plays the day again and shows the new time. The limit: it names one cause, and says "still too slow" when more is wrong.

![After an engineer leaves: why each piece is needed, and what one more person brings back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/alert-promise-quarter-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[tables.ts: reads the tables] --> P[plan.ts: compares all plans]
  P --> D[delivery.ts: plays each day]
  P --> R[React page]
  D --> R
  F[FastAPI: serves the files] -.-> R
```

## Stack

| Layer | Choice |
|---|---|
| Page and logic | React 18, TypeScript, Vite, running in the browser |
| Server | Python 3.11, FastAPI, Uvicorn, only for the files and `/health` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/alert-promise-quarter-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn promise.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** what you type stays in the browser tab. The server has no address that takes data.
- **The five days:** an ordinary day, a warning behind the newsletters, one storm at several customers, a text provider down, a cloud zone lost.
- **On a phone:** each row of the wide tables becomes a card, so no number is off the screen.
- **Email is left out:** the model does not count it, because people may not read it in time.
- **Team weeks:** the share for support and incidents comes off each person's weeks. A contractor's or a hire's weeks are taken as given.
- **Work is all or nothing:** a piece is done this quarter or not. Order within the quarter is not planned.
- **Tests:** delivery times and plans worked out by hand, and a comparison with a plain search over the full set.
- **Not included:** sign-in, a ticket system, live measurements, and what a late alert costs.
