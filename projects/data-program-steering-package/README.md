# Data Program Steering Package

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-program-steering-package-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Four things go wrong on a client's data platform in one week, and each answer changes the others. For the
director who owns scope, dates and margin, this app works out which answers to take to the steering committee:
what to charge, what to carry, what to move, and what the client can still sign for.

**Live demo: [data-program-steering-package-demo.tanglement.dev](https://data-program-steering-package-demo.tanglement.dev)**

The program, its people, prices and events are invented.

![Saying yes to everything for free breaks two limits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-program-steering-package/docs/screenshot.png)

## Try it

1. Read the red box. Say yes to everything for free, and the board pack is 5 working days late with a margin of 26.7%.
2. Press **Use the best of the** 24 packages that work. The paid change moves behind the board pack, and the client is asked for $47,300 of the $50,000 it can sign for.
3. Under the late finance system, pick **Wait and charge the standing time**. The board pack slips by 1 working day, and the claim is worth only $4,200, because the team fills most of the wait with other work.
4. Press **Let a week pass without an answer**. The deadline for the written notice is over, so the claim is gone. After a second week no mix of answers keeps every limit.
5. Press the offered change, to move the board pack to Mon 12 Apr, and see what that one change allows, or **Take back the week**.

## What it does

| Part | What it does |
|---|---|
| Top box | Dates, margin and the client's bill for your answers, against the limits |
| What came up, and your answers | Shows the program for each other answer, with the limit it breaks in red |
| The limits and the team | Margin floor, the client's reserve, due dates, people for each role |
| The work, layer by layer | Bronze, silver, gold and reports on a calendar |
| Note for the meeting | What to decide, what to know, dates and money |
| Use your own program | Reads your contract, work and events as text |

## Why it is built this way

- **The cause decides who can pay.** A delay the client caused can be charged, a new request can be a paid change, and our own mistake cannot be charged. The limit: the director says who caused it, and the app does not read the contract.
- **A claim has a deadline.** The contract asks for a written notice within five working days, and after that the money is lost. The limit: one rule for the whole contract, with no public holidays.
- **Standing time counts only when the team stands.** The app plans the program with and without the event and charges the extra days people stay. If other work fills the gap, the claim is worth nothing. The limit: a client may still dispute it.
- **Gold waits for good silver.** Revenue cannot start on a customer table that fails its quality rule, unless the sponsor accepts it until the handover. In the sample that waiver earns $320 more, and the app still suggests the correction. The limit: the quality figure is typed in and not measured.
- **All packages are compared.** The sample has 120 mixes of answers, and the app plans each one. The limit: a plan is the best of up to 121 orders of the work, so a better order can exist.

![The suggested package, and what each other answer would do](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-program-steering-package/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps the program and answers] -->|POST /api/board| A[FastAPI]
  B -->|POST /api/week| A
  T[Program as YAML] -->|POST /api/read| M[model.py: checks]
  A --> M --> P[package.py: prices, margin, limits]
  P --> S[schedule.py: people, gates, days]
  P --> R[board.py: suggestion, reasons, note]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Planning and prices | Python 3.11, Pydantic |
| API | FastAPI |
| Page | JavaScript, HTML and CSS without a build step |
| Tests | pytest with hand-worked cases |

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn steeringpack.main:app --port 8080
```

## Technical details

- **Suggestion:** the fewest broken limits, then the least late, then the least the client has to give up, then the best profit or the smallest bill, as you choose.
- **Margin:** fee plus paid changes, less what is spent, the people still needed and the warehouse overage, divided by fee plus paid changes. It is rounded down.
- **People:** paid from today until the last item of their role is finished.
- **Due on a weekend:** counts as due on the Friday before.
- **A week without an answer:** the team goes on with what is not waiting. Its cost, the overage and the lost days go into the next plan.
- **When no package works:** the app looks for one date, margin or reserve that would let a package through.
- **Privacy:** nothing is written to disk. The last eight programs stay in memory.
- **Limits:** 40 items, 6 events, 5 answers for each event and 300 packages.
- **Not included:** a language model, sign-in, holidays, part-time people, and links to a ticket system or a warehouse bill.
