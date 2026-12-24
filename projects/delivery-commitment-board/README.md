# Delivery Commitment Board

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-commitment-board-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A team leader has promised several pieces of work this quarter and needs to know early which ones
will be late. This board works out a finish week for each promise, shows what it waits on, and
drafts the message to the people who depend on it.

**Live demo: [delivery-commitment-board-demo.tanglement.dev](https://delivery-commitment-board-demo.tanglement.dev)**

The teams, people, work and clinics are all invented.

![The board with three commitments that will miss their week, and the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-commitment-board/docs/main.webp)

## Try it

1. Press **Reset sample data**. Three of eight commitments show **Will miss**, and the **Why** column gives the reason.
2. Click **Reminders timed from the clinic schedule**, then **Draft notice with AI**. You get a note that moves the work from week 10 to week 11. The line below names the writer and the check.
3. Under **Try a staffing change**, move one engineer from Applications to Clinical Integrations with **Move engineer**. No commitment shows **Will miss** now, and three show **At risk**.
4. Click the same commitment, type a reason in **Reason** and press **Renegotiate date**. The row shows the new week and the old one.
5. Under **Systems and owners**, pick Jo for **Carrier delivery receipts**. Under **Growth goals**, type a goal for Jo and press **Save goal**. Both counts at the top go down by one.

## What it does

| Part | What it shows |
|---|---|
| **Commitments** | Promised week, forecast week, status and reason for eight pieces of work, worst first |
| **Try a staffing change** | The engineers in five teams, and a move of one engineer that updates the forecasts |
| Commitment details | A form for a new date, and a draft notice when the date moves |
| **Systems and owners** | Six systems, who owns them, and whether their documents are out of date |
| **Growth goals** | Ten people and their goal for the quarter |

## How the AI is kept honest

- **The forecast is calculated, not typed.** It comes from effort, team size and what the work waits on, and no model takes part. The effort is still a human estimate, and the rule is simple: one item at a time per team, in whole weeks.
- **A late item delays the work that needs it.** This holds across teams: one slow item puts two others in danger in the sample data. The links between items are fixed, and the page cannot edit them.
- **A new date that would miss again is refused.** The date must also be later than the old one. A staffing change made afterwards can still turn it into a miss.
- **The model writes the notice, and code checks it.** The draft must name the work, give both weeks and put no other number after the word "week". A failed draft, or no reply, gives a standard text. The check does not follow the meaning: a draft with the two weeks swapped and one with an invented reason both passed in a test.

![A draft notice with its source and the result of the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-commitment-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> P[(PostgreSQL)]
  A --> R[rules.py: forecast]
  A --> I[ai.py: draft and check]
  I --> M[Model gateway, optional]
  I -->|draft fails or no reply| T[Standard text]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | React 18 and TypeScript, built with Vite |
| Data | PostgreSQL through psycopg, plain SQL |
| AI | A chat model behind a gateway, called with the standard library |
| Tests | pytest against a real PostgreSQL, and Vitest for the page logic |

## Run it

Needs Python 3.11 or newer, Node 22, and a PostgreSQL server where your user may create a database. The app deletes and refills its tables at each start, so give it a database of its own.

```bash
cd projects/delivery-commitment-board
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
createdb commitments
export DATABASE_URL=postgresql:///commitments
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
export LLM_GATEWAY_URL=   # optional: address of a chat gateway
python -m commitboard
```

Then open http://localhost:8080. Without a model, notices read "Standard template (no model)".

## Technical details

- **Status:** "Will miss" is a forecast after the promised week, "At risk" is the same week, and "On track" is earlier.
- **Moving engineers:** a team keeps at least one. A move changes the forecast at once, with no time lost for learning the new work.
- **Owners:** the server accepts only someone from the team that runs the system.
- **Goals:** ten characters are enough to save one. The board does not judge the content.
- **Privacy:** no sign-in. Visitors share one board, and a restart or a reset restores the sample data. A draft sends the title, weeks, purpose, reason and the visitor's network address to the gateway, if one is set.
- **Tests:** they cover the forecast, staffing, new dates, the draft checks, owners, goals and a loop in the links.
- **Not included:** adding commitments, holidays, part-time work and sending the notice.
