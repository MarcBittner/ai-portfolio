# Build an index by talking it through

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://index-methodology-chat-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An investor has an idea about where the world is going and wants to turn it into an index: a list of
companies, a weight for each, and written rules that say why. This app lets them do that by
chatting. A model proposes each rule change, code checks it, a backtest scores it, and each change
is kept as a version they can compare or restore.

**Live demo: [index-methodology-chat-demo.tanglement.dev](https://index-methodology-chat-demo.tanglement.dev)**

The companies and prices are invented. This is not investment advice.

![The backtest and holdings after three messages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/index-methodology-chat/docs/main.webp)

## Try it

1. Press **1. Thesis**, then **Send**. Version 1 appears with its **Rulebook**, a **Backtest** against an equal-weight baseline, and **Constituents at the latest rebalance** with the reason each company is in. The model is small and runs on a CPU, so allow up to a minute.
2. Press **2. Weighting**, then **Send**. Version 2 lists the rules that changed and how return, volatility, worst drop and turnover moved.
3. Press **3. Widen**, then **Send**. A theme is added and a size screen drops the smaller companies.
4. Press **4. Hindsight**, then **Send**. The request is refused by code before a model is called, because picking past winners would flatter the backtest.
5. Under **Versions**, press **Restore** on version 1. It comes back as version 4 with the same fingerprint, and the earlier versions stay.

## What it does

| Part | What it does |
|---|---|
| Chat box | Takes a thesis or a change in plain words, and shows who answered and what code rejected |
| Rulebook | Six numbered rules written from the stored settings |
| Backtest | Index level over four years, with metrics compared to the previous version |
| Constituents | Companies, what each does, weight, and why it is in |
| Versions | Each change with its fingerprint and a restore button |

## How the AI is kept honest

- **The model proposes a patch and code applies it.** The patch may set a fixed list of fields. Unknown themes are dropped, and out-of-range numbers are clamped and listed on the page. The limit: a value that is in range but not what you meant gets through, which is why each change is shown.
- **A theme you said no to stays out.** Code reads the words after "no", "without" or "avoid" and overrides the model. This works for the theme words the code knows, not for each way of saying no.
- **Hindsight requests are refused before the model.** Patterns catch wording such as "went up the most". A request phrased another way reaches the model, which can still only set the allowed fields.
- **The model's sentence is checked for numbers.** If it quotes a number that is not in its proposed change, the sentence is dropped and the page says so. It does not check the words around a number.
- **Backtest figures come from code.** The same rules give the same result, so a moved number points to a changed rule. The prices are synthetic, so the figures show the mechanism and nothing about real markets.
- **It still works without a model.** A keyword reader takes over and the page says so. It understands less than the model does.

![A refused hindsight request above the version history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/index-methodology-chat/docs/refused.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Refusal patterns]
  R --> M[Model proposes a patch]
  R -. no model .-> K[Keyword reader]
  M --> C[Code checks and applies]
  K --> C
  C --> T[Backtest] --> V[Version list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One file of plain HTML and JavaScript with an SVG chart |
| AI | A model behind an OpenAI-style chat endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q && ruff check src tests
uvicorn index_chat.api:app --app-dir src --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` the keyword reader answers.

## Technical details

- **Methodology:** themes, exclusions, a size screen, how many companies, weighting (equal, market cap or momentum), a per-company cap and a rebalance schedule. It is stored as data, and the rulebook is written from it.
- **No look-ahead:** size and momentum are measured as of each rebalance date.
- **Backtest:** starts at 1000 after a 12-month warm-up so momentum has data. Weights drift with prices between rebalances. Turnover is half the sum of weight changes. Weight that the cap leaves unplaced is held as cash at zero return.
- **Data:** 27 invented companies in 10 themes with a seeded 60-month price history.
- **Privacy:** sessions are kept in memory, up to 500 of them with 30 versions each, and are lost on restart. Messages are sent to the model endpoint.
- **Not included:** dividends, fees, spreads, corporate actions, liquidity screens, a database. Market cap is scaled from one figure by price, so share count changes are ignored.

The rules are in `src/index_chat/methodology.py`, the model and patch checks in `agent.py`, the backtest in `backtest.py`.
