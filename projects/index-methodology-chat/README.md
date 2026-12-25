# Build an index by talking it through

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://index-methodology-chat-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An investor has an idea about where the world is going and wants to turn it into an index: a list
of companies, a weight for each, and written rules that say why. This app lets them build it by
chatting, tests each version on past prices, and keeps the versions so they can go back.

**Live demo: [index-methodology-chat-demo.tanglement.dev](https://index-methodology-chat-demo.tanglement.dev)**

The companies and prices are invented. This is not investment advice.

![The main screen with a built index, its backtest and its companies](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/index-methodology-chat/docs/main.webp)

## Try it

1. Press **1. Thesis**, then **Send**. Version 1 appears with a **Rulebook**, a **Backtest** chart and the companies chosen, each with a reason. A line under the box says who answered. A connected model may read a message differently.
2. Press **2. Weighting**, then **Send**. Version 2 weights by market cap with a 20% limit per company, and the table shows how return and risk moved.
3. Press **3. Widen**, then **Send**. Cooling companies are added and companies under 5 billion dollars are dropped.
4. Press **4. Hindsight**, then **Send**. The request is refused before any model is called.
5. Under **Versions**, press **Restore** on version 1. It returns as version 4 with the same fingerprint.

## What it does

| Part | What it does |
|---|---|
| Message box | Takes an idea or a change in plain words, and shows who answered and the notes from code checks |
| Rulebook | Six numbered rules written from the stored settings |
| Backtest | Index level by month after a one-year warm-up, with figures compared to the previous version |
| Constituents | Companies picked at the last month of data, with weight and reason |
| Versions | Each change with its fingerprint; older versions have a restore button |

## How the AI is kept honest

- **The model proposes a change and code applies it.** Only a fixed list of rule fields is read. An unknown theme to add is dropped and listed on the page, and a company limit the model gives as the number 90 becomes 50, with a note. Limit: a value inside the range that is not what you meant gets through, which is why each change is shown.
- **Some requests are refused before the model.** Patterns catch wording such as "went up the most", "top performing", "guarantee" or "double my money". Limit: "the stocks that rose the most" gets past them.
- **Keyword rules stand in for the model.** They answer when no model is set, the endpoint returns an HTTP error, or its reply holds no readable JSON object, and the page says so. Limit: some malformed responses return a server error instead.

![The screen after working through the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/index-methodology-chat/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Refusal patterns]
  R --> M[Model proposes a change]
  R -. no model .-> K[Keyword rules]
  M -. no usable answer .-> K
  M --> C[Code checks and applies]
  K --> C
  C --> T[Backtest] --> V[Versions in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script and an SVG chart |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q && python -m ruff check src tests
uvicorn index_chat.api:app --app-dir src --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the keyword rules answer.

## Technical details

- **Rules:** themes, exclusions, a size screen, how many companies, weighting (equal, market cap or momentum), a limit per company and a rebalance schedule. They are stored as data.
- **Timing:** size and momentum are measured as of each rebalance month.
- **Backtest:** starts at 1000 after a 12-month warm-up. Weight that the per-company limit leaves unplaced is held as cash at zero return. The same rules give the same figures.
- **Data:** 27 invented companies in 10 themes with 60 months of seeded prices.
- **Privacy:** sessions are kept in memory, up to 500 with 30 versions each, and are lost on restart. When a model is set, messages that pass the refusal patterns go to it with the current rules and an IP address.
- **Not included:** dividends, fees, spreads or a database.
