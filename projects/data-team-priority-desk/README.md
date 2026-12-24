# Data Team Priority Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-team-priority-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

Five departments of a training company send questions to a data team of four. This desk shows
what the team takes on in the next two weeks, what waits and why, and which customers are
slipping before their contract renews.

**Live demo: [data-team-priority-desk-demo.tanglement.dev](https://data-team-priority-desk-demo.tanglement.dev)**

The company, its customers and the requests are invented.

![This sprint: four people's days, the requests taken and the ones that wait](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-team-priority-desk/docs/main.webp)

## Try it

1. Open **This sprint**. Each person has eight days, filled from the top of a ranked queue. Under **Not now**, R-10 waits because nobody named the decision it supports.
2. In the R-07 row, press **Draft reply**. You get a message for the person who asked, with the reason.
3. Press **Pull into sprint** in the same row. R-07 gets an owner, and a line above the tables says that R-01 moved out to make room.
4. Open **Renewals at risk** and press **Write Monday's leadership note**. It covers the three largest accounts to act on, and says whether a model or the fixed template wrote it. Open **What was sent to the model** to see codes and figures, with no customer names.
5. Open **One definition**. Two departments counted active learners as 3,485 and 107. The agreed count is 1,316, with the SQL below it.

## Screens

| Screen | What it does |
|---|---|
| This sprint | Ranks requests, assigns them to people and suggests a kind of fix |
| Renewals at risk | Lists accounts with a drop in learners or many open tickets before renewal, and writes a note about them |
| One definition | Compares two old counts with the agreed one and shows the result of the data checks |

## How the AI is kept honest

- **Rules make the plan, not the model.** A request scores by money at stake, how soon it is needed and the days it takes. The money and the days are what people typed in, so a wrong guess gives a wrong rank.
- **The model gets codes, not customer names.** The prompt holds an account code, segment, yearly value, renewal date in days, drop in learners, open tickets and next step. The server puts the names back afterwards. Yearly values do leave the system.
- **Code checks the note before you see it.** A draft that leaves out an account, adds one or uses a new dollar figure is replaced by a template. Percentages and amounts in words are not checked: a draft saying "down 99%" passed.
- **Data checks run before the page has data.** Fifteen dbt checks run when the image is built, and a failed one stops the build. They mostly look at keys, allowed values and links between tables. One compares source numbers: passed skill checks against taken ones.

![The leadership note beside the text that was sent to the model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-team-priority-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Seed files] --> D[dbt build with checks] --> W[(DuckDB, read only)]
  B[Browser page] --> A[FastAPI app]
  A --> P[Planner: rank and assign]
  A --> W
  W -->|codes and figures| M[Model gateway]
  M --> K[Note check]
  K -->|pass| N[Leadership note]
  K -->|fail or no model| T[Fixed template] --> N
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Data | DuckDB, built by dbt from CSV files |
| Page | HTML and JavaScript files, no build step |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL`, with a template when there is none |
| Tests | pytest and dbt data checks |

## Run it

Needs Python 3.11 or later. The `dbt` step builds the data file, and without it parts of the app answer with an error.

```bash
cd projects/data-team-priority-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd dbt && python -m dbt.cli.main build --profiles-dir . && cd ..
pytest
uvicorn priodesk.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Data:** thirteen requests, 60 accounts and 3,670 learner seats, as of 4 January 2027. `dbt/generate_seeds.py` writes the seed files.
- **Privacy:** the server keeps no visitor state. Requests you add stay in the page and are gone after a reload. For the note, the visitor's network address goes to the gateway as an id.
- **Model:** `LLM_GATEWAY_URL` points at a chat completions gateway. The request sends no API key and no model name.
- **Risk rule:** "act now" means learners dropped by 25% or more and the contract renews within 90 days. It is a fixed rule, not a forecast.
- **Planning limits:** a request takes one person, and nothing is split. A request longer than eight days waits even if you pull it in.
- **Tests:** they run a real dbt build, then cover the planner, the risk rule, the definitions and the note check.
- **Not included:** sign-in, saved plans, a scheduler and a link to a real warehouse.
