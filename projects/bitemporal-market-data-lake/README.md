# Market prices that remember when they became known

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bitemporal-market-data-lake.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A price can be corrected after you acted on it. This small data lake answers two questions about
a closing price: what it was, and what was known about it on an earlier day. A plain question
becomes a structured query that code checks before SQL runs it.

**Live demo: [bitemporal-market-data-lake.demo.tanglement.ai](https://bitemporal-market-data-lake.demo.tanglement.ai)**

All securities, vendors and prices are invented.

![A price as known on an earlier date, with its later revision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bitemporal-market-data-lake/docs/main.webp)

## Try it

1. Press **What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?** The answer is 100.00, and a later version of 98.40 is marked as not visible.
2. Press **What was CRVN's return from 2024-05-31 to 2024-06-04?** The answer adjusts for a 2-for-1 split and says so.
3. Press **Rank securities by 2-day return on 2024-05-22 using only what we knew then**. A second table ranks with today's data and lists what leaked.
4. Press **Show EMBR close on June 4**. It runs in the AI agent role, which this vendor's licence shuts out, so the request is denied.
5. Open **Feed log** to see the bad batches, then **Eval** for the checks.

## Screens

| Screen | What it shows |
|---|---|
| Ask | A question box, with the answer and its evidence |
| Feed log | Vendor batches with repeats, late rows, rejects, a held back batch and an outage |
| Eval | 14 planner cases and six checks on the store, with pass or fail |

## How the AI is kept honest

- **A model plan is checked before it runs.** Its dates are compared with the question and the data's range, and after a rejected plan the rule plan is tried. The limit: month names are read as 2024, and the model's choice of security and operation is not compared with the question.
- **A model sentence's digits are checked against the result.** A sentence is not shown when a run of digits in it is missing from the result. The limit: runs are compared one by one, figures written as words pass, and signs and order are not compared, so "-3.6%" passes where the result says "+3.6%".
- **The agent role is refused a restricted price by code.** A ranking skips that security. The limit: you pick the role from a list with no sign-in, and a listing of securities still names it.

![A ranking as known then and with hindsight, with the leaks listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bitemporal-market-data-lake/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  V[Three vendor feeds] --> N[Normalise and reject bad rows] --> D[(SQLite in memory)]
  Q[Question] --> P[Rule plan or model plan] --> C[Plan checks] --> E[Query engine]
  P -. model option .-> G[Model gateway]
  D --> E --> U[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Store | SQLite in memory, window functions |
| Screen | One static HTML page |
| Model | Rule planner by default; a chat completions gateway when chosen |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/bitemporal-market-data-lake
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m btlake.evaluate
uvicorn btlake.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Rule planner limits:** it reads four operations: close, return, rank and universe. "What was the volume for AURX on 2024-05-20?" is answered with the close. "As of May 31, what was AURX close on May 20?" is read as the close on May 31, so check the plan shown. A ranking dated on a weekend or holiday inside the data range fails with an error.
- **Privacy:** there is no sign-in. With the model option chosen, your question and an address taken from the request go to the gateway, and a successful result too. `LLM_GATEWAY_URL` sets it; unset, a shared public gateway is used.
- **Data:** six securities, one price field, 2024-05-13 to 2024-06-28. The feeds are loaded at start and a restart rebuilds them.
- **Bad input:** a non-positive price is rejected row by row. The sample vendor B batch with an unmapped price column is held back. A value equal to the one already known at that time is skipped.
- **Interfaces:** programs can call `/ask`, `/guided`, `/batches`, `/catalog`, `/eval` and `/health`.
- **Not included:** intraday data, choosing between vendors that disagree, and storage that survives a restart.
