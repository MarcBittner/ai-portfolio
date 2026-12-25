# Questions about past construction estimates

[![live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://estimate-figure-provenance-assistant.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![license](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)

An estimator who signs a total needs to know where each number came from. This app answers questions about past estimates using figures computed in code, and shows their definitions.

**Live demo: [estimate-figure-provenance-assistant.demo.tanglement.ai](https://estimate-figure-provenance-assistant.demo.tanglement.ai)**

All estimates are invented.

![An answer with the figures behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/estimate-figure-provenance-assistant/docs/main.webp)

## Try it

1. Untick **model routes the question and adds a checked one-line takeaway**, so keyword rules choose the tool.
2. Press **What did drywall cost on our last three hospital jobs?** You see three unit costs, the weighted average and a table titled "Figures behind this answer".
3. Press **Why did the Northgate Tower estimate go up?** The change in total is split by line, largest first, plus overhead, profit and contingency.
4. Press **Raise HVAC 10% on Cedar Ridge Elementary**, then **Approve as the estimator**. The estimate grid does not change.
5. Tick **simulate a tool that defines "total" differently (drops overhead and contingency)**, type "What is the total for the Parkside Office Block?" and press **Ask**. The answer is withheld and shows both numbers.

## What it does

| Part of the page | What it does |
|---|---|
| Question box and sample buttons | Takes a question and shows the answer, tool and figures |
| **Run eval** | Runs six fixed questions with keyword rules and reports whether the gate passes |
| The estimate grid | Lines, quantities, unit costs and totals for each estimate version |
| Code and model table | Which steps are done by code and which by the model |

The five tools cover unit cost by trade, an estimate total, why a total changed, a check for old prices and missing scope, and a proposed price change.

## How the AI is kept honest

- **The model picks a tool, code writes the answer.** With the model on, its reply must name one tool with allowed arguments, or say none. The limit: a valid but wrong pick answers a different question, and the small model on the live demo has refused questions the rules handle.
- **Current totals and per-estimate rates are compared with the grid.** The limit: other figures are not compared, such as the weighted average, line changes and a proposal's new total.
- **A change is only proposed.** There is no tool that applies, deletes or sends. The limit: approval has no login, takes any approver name and only records an entry.

![A withheld answer showing two different totals](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/estimate-figure-provenance-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI]
  A --> R[Router]
  R -.->|optional| M[Model endpoint]
  R --> T[Five tools]
  T --> G[Figure registry]
  A --> C[Grid check]
  G --> D[(Estimates in code)]
  C --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Data | Estimates written in `data.py`; approvals in memory |
| Model | Optional chat-completions endpoint |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/estimate-figure-provenance-assistant
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn figures.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to a service that accepts a chat-completions request with no model name or key. Without it, keyword rules choose the tool.

## Technical details

- **Money:** kept in whole cents. A total is direct cost plus 11% overhead and profit plus 3% contingency, each rounded down separately. Answer text shows amounts of a thousand dollars or more in whole dollars.
- **Grid:** `appview.py` builds the grid totals from the rows with its own arithmetic, separate from `registry.py`.
- **Refused words:** a question containing words such as delete or send gets no tool.
- **Privacy:** there is no login and the approval list is shared by all visitors. With a model set and the box ticked, the app can send it the question and the answer text, with the visitor's address as an identifier.
- **Failures:** an unreachable model falls back to keyword rules, and the page says so. A wrong address or an oddly shaped reply can fail the request.
- **Tests:** `pytest -q` covers the arithmetic, the grid check, refusals, approval and the eval.
- **Not included:** a database, user accounts or any write to an estimate.
