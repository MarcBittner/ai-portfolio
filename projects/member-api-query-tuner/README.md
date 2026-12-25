# Fixing slow queries in a health coaching app, with proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-api-query-tuner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Members and coaches wait when an app's database queries are slow, and a wrong speed fix can
quietly change what they see. This app proposes a fix for a slow query, runs it on a copy of
the data, and accepts it only if the row values match after rounding and the work drops.

**Live demo: [member-api-query-tuner.demo.tanglement.ai](https://member-api-query-tuner.demo.tanglement.ai)**

All members, coaches and messages are invented.

![A verified fix for a slow timeline query, with the plan before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-api-query-tuner/docs/main.webp)

## Try it

1. With **Timeline, deep page** selected, press **Tune it**. You see the query plan before and after, the work each one took, a rewritten query and a migration plan.
2. Press **Approve (simulated)**. The decision appears under **Audit**. Nothing runs against a real database.
3. Pick **Coach inbox, unread only** and press **Ask the model first**. The page shows how the model path went. A rejected proposal is marked, and the built-in advisor's fix is shown instead.
4. Pick **Member profile** and press **Tune it**. The verdict says there is nothing to change.
5. Under **Try a bad proposal**, press **Index on a column that does not exist**, **Rewrite that drops the unread filter** and **Rewrite that smuggles in a second statement**. Each one is rejected with a reason.

## Screens

| Screen | What it does |
|---|---|
| Tune | Pick one of five queries and tune it. When a fix passes, read the proof and approve or reject the migration |
| Eval | Shows how the built-in cases and bad proposals did |

## How the AI is kept honest

- **A passing proposal has been run.** The original and the changed query both run on a copy of the data. The rows must match in order, with decimals rounded to three places, and the old work divided by the new, rounded to one decimal, must be 2.0 or more. This proves the match for the sample values used, not for every input.
- **A new index has to show in the plan.** A proposal is rejected if the query plan does not name its new index.
- **A rewritten query is also checked as text.** It must start with `SELECT` and hold one statement, with no comments and no listed write keywords. This is a word check, not a SQL parser.
- **A model proposal that fails the checks is marked.** The page shows the reason, then the advisor's fix. Some malformed replies end in a server error instead.

![A rejected bad proposal with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-api-query-tuner/docs/after.webp)

The migration plan is written for Postgres. For a new index it sets a lock timeout, builds the
index without blocking writes, checks that it is valid and gives a rollback statement.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Rule-based advisor]
  A -.->|optional| G[Model gateway]
  R --> V[Verifier]
  G --> V
  V --> S[(SQLite copy of the data)]
  V --> M[Migration plan]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One static HTML file with its script inside |
| Data | SQLite in memory, built from a fixed seed |
| AI | An optional gateway with a chat completions endpoint |
| Tests | pytest, and an offline evaluation that exits with an error if a case fails |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/member-api-query-tuner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m qtune.evaluate
PYTHONPATH=src uvicorn qtune.api:app --port 8080
```

Open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to point the app at a model.

## Technical details

- **Data:** 400 members, 40,000 habit events over 90 days and 6,000 coach messages, rebuilt at each start. The tables start with primary keys only.
- **Work measure:** SQLite virtual machine steps, counted after one warm-up run. It stands in for cost and is not Postgres timing.
- **Postgres:** the migration statements are generated and never executed. SQLite chooses plans differently, so test them on Postgres before use.
- **Advisor:** fixed rules for the query shapes in this app. It is not a general SQL tuner.
- **Approvals:** simulated, kept in memory, shared by all visitors and lost at restart. Past about 200 runs the run numbers repeat, so an approval can land on another run. There is no sign in.
- **Model:** receives a fixed instruction, a note that only primary keys are indexed, the table and column names and the query text, not the rows. The gateway also gets an id read from the request, which a caller can set.
- **Evaluation:** the cases and the data come from this project, so it guards against regressions and says nothing about accuracy on real workloads.
