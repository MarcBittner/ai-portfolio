# Court order docket update

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://court-order-docket-update-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A court moves a trial, and a law firm must work out which other deadlines move with it. Some are
counted back from trial. Others were set by the court and stay, and missing one can cost the case.
This app reads the order, recounts the calendar, and stops where a person must decide.

**Live demo: [court-order-docket-update-demo.tanglement.dev](https://court-order-docket-update-demo.tanglement.dev)**

The case, the orders and the dates are invented.

![The order on the left and the calendar with what moves and what stays on the right](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/court-order-docket-update/docs/screenshot.png)

## Try it

1. Press **Read the order**. The trial moves to September 20. **Expert disclosures** stay, still due in 8 days.
2. The order says Friday, June 12, but that day is a Saturday. Under **A person must decide**, press June 11, marked **the earlier, safer date**. The last day to serve written discovery follows to May 12.
3. Press **Last day for an offer of judgment**. The steps show that 14 days before trial is Labor Day, so the count goes back to September 3.
4. Press the dark button that puts 7 changes **on the calendar**. The changes are listed below, and **Undo** brings the old dates back.
5. Press **Reset sample data**, then **Try a wrong AI reading**. Three planted false claims are refused, each with the reason.

## What it does

| Part | What it does |
|---|---|
| The order that just came in | Three sample orders, or your own text pasted in, with the sentences that count marked |
| A person must decide | One question for each doubt, such as a weekday that does not fit its date |
| What this order does to the calendar | Old and new date of each deadline, with the counting steps |
| Add a deadline | Your own deadline: set by the court, agreed, counted from service or counted from another deadline |
| What was changed | Approved orders, line by line |

## How the AI is kept honest

- **A claim without the order's own words is refused.** The quote must be in the order, name the deadline and hold the new date or number of days. A sentence that reports a request or a denial does not count. The limit: this checks words, not legal meaning.
- **Fixed rules read the same order.** If they see a change that the model missed or read differently, a person is asked. The limit: the rules know common phrases, and a date they cannot place becomes a question.
- **The model does no counting.** Days, weekends, federal holidays and the 3 days for service by mail are counted by code. The limit: state holidays and local court rules are not included.
- **The screen says who read the order.** Without a model, or when it fails, the fixed rules do the reading and the page names the reason.
- **What you approve is what is written.** The server plans again and compares. If the calendar or the plan differs, it writes nothing and the page shows the new plan.

![False claims refused and an open question above the calendar](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/court-order-docket-update/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[reader.py: fixed rules]
  A -. optional .-> M[Model gateway]
  M --> V[plan.py: check, compare, plan]
  R --> V
  V --> C[counting.py: days and holidays]
  A --> D[(SQLite)]
  B -. copy after a restart .-> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite, one workspace for each browser |
| AI | Optional gateway with a `/v1/chat/completions` address, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/court-order-docket-update
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn docketupdate.main:app --app-dir src --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Counting:** `count` in `src/docketupdate/counting.py` follows Federal Rule of Civil Procedure 6. A period before an event that ends on a closed day goes further back. A date the court names is not moved.
- **Dependencies:** a counted deadline stores what it counts from. When that date moves it is counted again, not shifted.
- **Restart:** the database is emptied at each start. The browser keeps a copy of its own calendar and hands it back.
- **Two tabs:** a change carries the version it was made against. An older one is answered with 409.
- **Privacy:** there is no sign-in. A workspace is reached by a random address kept in the browser. The order's full text is not stored. If a gateway is set, the text is sent to it.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional. One server makes at most 120 model calls an hour.
- **Limits:** 12,000 characters and 80 dates in an order, 60 deadlines on a calendar, one matter.
- **Tests:** dates counted by hand, sentences in the forms courts use, refused claims, conflicts, undo, a restart, and a broken gateway.
- **Not included:** PDF files, reminders and court filing systems. This is not legal advice.
