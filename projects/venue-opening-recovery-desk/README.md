# Venue opening recovery desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://venue-opening-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A technology leader is fitting out several immersive cinema rooms at once. A seat set fails its
factory test, and the rooms share kits and install crews, so one failure can delay three openings.
This desk finds the cheapest recovery and says which opening it gives up, and why.

**Live demo: [venue-opening-recovery-desk-demo.tanglement.dev](https://venue-opening-recovery-desk-demo.tanglement.dev)**

All rooms, films, kits, crews and prices are invented.

![Eight venue openings on a timeline, three of them late after a failed factory test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/venue-opening-recovery-desk/docs/screenshot.png)

## Try it

1. Read the first box. SEAT-01 failed its factory acceptance test, so 3 of 8 rooms miss their date. Press **Find the cheapest recovery**. The plan spends $160k, gives up Bogotá by 3 days, and cuts the total from $1,807k to $365k.
2. Under **Dates you have promised**, tick **Hold** Bogotá. The line above the rules now gives up Toronto instead, and the total rises to $520k. **Go to the plan** lists each decision that changed. Untick it again.
3. Press **Approve this plan**. The kit moves, crews and air freight become the new starting point.
4. Under **When a date slips**, leave SEAT-01 and 10 days, and press **Apply the slip**. The second failure now also delays São Paulo.
5. Press **Find the cheapest recovery** again. Two crew changes for $12k bring São Paulo back on time.

## What it does

| Part | What it does |
|---|---|
| Openings | A timeline of rooms, crews and film dates. Press a room to see what sets its date |
| Recovery plan | Compares the plan as it stands, air freight alone, and the best plan found |
| What you decide | Each decision with its price, and what the best plan costs without it |
| Your rules | The changes the plan may use, the dates you hold, and your spending limit |
| When a date slips | Delays a kit, and lists the dates with the fewest days to spare |
| Messages for this plan | Text for headquarters, partners and project managers, ready to copy |
| Change the facts | Dates, prices and working times, each editable |
| Use your own tables | Loads your rooms, kits and crews from pasted text or a file |

## Why it is built this way

- **A room date has to survive its drawings.** The partner's date counts only if the Facility Impact drawing, single line and network topology went out early enough for the building work. The limit: the lead times are the same for each room.
- **A kit goes only where it fits.** It needs the same power and enough seats or screen width, and racks stay with their room. The limit: throw distance, floor load and local approvals are not checked.
- **The search proves its answer, or says it did not.** Tests compare its total with plain enumeration on 300 random small programs. The limit: large tables with many equal rooms can run out of search steps. The page then says so and shows the best plan found.
- **Giving up a room has a price.** For a late room the desk solves again with that date held, and shows the difference. The limit: it is only as good as the costs you enter for missing a date.
- **Approved money is not charged twice.** Approved moves, flights and crews carry over, so the second recovery compares only new spending. The limit: there is no undo, only a reset to the sample.

![The recovery plan with its cost, its decisions and the room it gives up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/venue-opening-recovery-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  U[Dates, prices and rules] --> A[React page]
  A --> W[Web worker: advice.ts]
  W --> E[engine.ts: dates and search]
  E --> W --> A
  T[Pasted tables] --> C[tables.ts: checks] --> A
  S[FastAPI] -->|built files| A
```

## Stack

| Layer | Choice |
|---|---|
| Page and planner | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/venue-opening-recovery-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn openingdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the planner runs in the browser. The server hands out files and answers `/health`. Your changes are kept in the browser's local storage until you press Reset sample data.
- **Dates:** days are calendar days, counted from a planning date you can change. A crew starts on the first day it can work straight through.
- **Limits:** up to 9 rooms, 6 crews and 60 kits. A crew does one room at a time, with the same travel time between rooms.
- **Money:** a late room costs a fixed sum plus a sum per day. Opening early earns nothing.
- **Pilot room:** a test room for a new format queues for the same crews and kits as the partner rooms, with a funding review as its date.
- **Not included:** install work already done when the planning date moves on, sign-in, shared editing, sending messages, links to purchasing or project systems, spare parts and support after opening.
