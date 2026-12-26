# Revenue number agent gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://revenue-number-agent-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A company keeps its customers in one system, its bills in another and its books in a third. The totals
look alike, so AI agents get to use them, while single customers are wrong. This app explains the gap
to the cent, says which agents may run on which customers, and stops writes that nothing proves.

**Live demo: [revenue-number-agent-gate-demo.tanglement.dev](https://revenue-number-agent-gate-demo.tanglement.dev)**

The company, its law firm customers and all amounts are invented.

![Three totals that nearly agree, the causes between them, and which agents may run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/revenue-number-agent-gate/docs/screenshot.png)

## Try it

1. Read the top: CRM and billing are only 0.5% apart, but 20 of 44 firms are wrong.
2. Under "Yearly price read as a monthly price", press **Correct in the data layer**. 2 more firms are right, and the gap grows from $234 to $5,057, because the errors had hidden each other. Press the second **Correct in the data layer** for the currency.
3. Press **Ask the agent for its changes**. With no model connected, 2 of 11 are refused, each with its reason.
4. Press **Write the proved changes**. Now 3 of 42 firms are wrong, and the renewal agent may work with 39.
5. Press **Make the billing load 56 hours old**. Each agent stops, because the billing contract allows 12 hours. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| Today's decision | The three totals, each cause with its firms, owner and notice, the verdict for each agent, and the write-back check |
| Tables and contracts | The tables as CSV, the contracts as YAML and the SQL that runs. Edit them or paste your own |

## How the AI is kept honest

- **Agents are judged firm by firm.** An agent may use a firm only when the systems it reads agree on it. A firm with the right amount but the wrong seats and price is held too. A report that states one total is judged by the share that no known mistake explains. A late load or an unsigned contract stops the agents that need it. The limit: this page gives the verdict, and it does not control a real agent.
- **A write needs proof from the system of record.** The new value must equal what that system holds, the contract must allow the field, and the firm must agree once the change is tried on a copy. The limit: if billing itself is wrong, the wrong value counts as proof.
- **An amount is explained only when the cause gives it.** A booking counts as explained when one known mistake, or two together, gives the booked amount within the tolerance. When two explanations fit equally well, it stays open. The limit: the list holds six mistakes, and a new kind shows as unexplained.
- **The model proposes and sees no personal field.** Fields that the contract lists under `personal` are left out of the request. With no usable answer, simple rules propose instead, and the page says so. The limit: firm names and prices do go to the model.

![The changes an agent proposed, with the refused ones and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/revenue-number-agent-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[CSV tables and YAML contracts] --> I[inputs.py: checks by line]
  I --> Q[bridge.sql and ledger.sql in DuckDB]
  Q --> D[decide.py: causes, agents, proof of a write]
  D --> P[React page]
  P -->|ask| A[agent.py: proposals]
  A -. optional .-> M[Model gateway]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Data | DuckDB in memory, SQL files, PyYAML |
| Page | TypeScript, React 19, Vite |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/revenue-number-agent-gate/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn revgate.main:app --port 8080
```

Open http://localhost:8080.

## Technical details

- **The SQL:** `bridge.sql` swaps one CRM field after another for billing's value, so the steps add up to the gap. It runs on DuckDB. It was not run on another warehouse.
- **Order of causes:** when a firm has several, the amount of each depends on the order of the steps. Their sum does not.
- **Privacy:** each question carries its tables to the server, which does not store them. Your edits stay in the browser tab. No visitor can send SQL.
- **Model:** `LLM_MODEL`, `LLM_API_KEY` and `LLM_TIMEOUT` are optional. At most 60 calls an hour.
- **Limits:** 2,000 rows a table, 300 KB each. Questions are worked out one at a time, so that many large ones fit in 256 MB. Revenue is seats times price for subscriptions running on the day, in US dollars. Discounts, credit notes and part months are not known. The ledger is compared for its last month only, and a firm that started or ended after that month is nobody's mistake.
- **Not included:** sign-in, links to real systems, sending notices, a history of loads.
