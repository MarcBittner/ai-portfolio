# Semantic Layer Analyst

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agentic-semantic-layer-analyst-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Business teams want to ask about sales in plain words, but an AI that writes its own
database queries can return a wrong number that looks right. This app lets people ask in
plain words and gets figures from metrics that were defined in advance. Its built-in planner
declines a question that names none of them.

**Live demo: [agentic-semantic-layer-analyst-demo.tanglement.ai](https://agentic-semantic-layer-analyst-demo.tanglement.ai)**

The sales table is invented: a made-up beverage and snacks company, the same on each start.

![The Ask tab with an answer, its bar chart and the agent trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agentic-semantic-layer-analyst/docs/main.webp)

## Try it

1. On **1 Ask**, press **Which region has the highest revenue?** The answer names West. Below it are the plan, the SQL that ran, and four checks.
2. Press **Compare revenue Q2 vs Q3 by region**. A period comparison runs, and the page names East as the biggest move, up 11.9%.
3. Press **Why did customer churn rise?** The agent says it did not run anything, and lists the metrics it does have.
4. Open **2 Semantic layer** to read the definition behind each metric.
5. Open **3 Evaluation** and press **Run the evaluation**. It lists 16 questions, each marked pass or fail, against a 90% gate.

## Screens

| Screen | What it does |
|---|---|
| Ask | Takes a question; shows the answer, the agent trace and the checks, plus a bar chart when rows come back |
| Semantic layer | Lists four metrics and four dimensions, with formulas and allowed values |
| Evaluation | Runs the labelled questions, four of which must be refused |
| Standards | Lists engineering rules for this system, with notes |

## How the AI is kept honest

- **The model plans; code writes the SQL.** A plan names a metric, dimensions and filter values. `compile_query` checks those names, builds the query and passes filter values as bound parameters. A test plan with SQL in a filter is rejected. Limit: this checks names, not meaning, so a valid plan for the wrong metric still runs.
- **A plan with an unknown metric or filter value is replaced, and the page says so.** The rule planner answers instead, with a note giving the reason. So are unknown dimensions and tools. Limit: a reply with empty content, or a plan of the wrong shape, can make the request fail with no answer shown.
- **Query answers are written by code, and their figures are checked.** Each figure is compared with the values in the returned rows and the row count, and the result is shown on the page. Limit: a figure from the wrong row would pass, so do whole numbers from 1 to 4, and a failed check does not withhold the answer.
- **The rule planner refuses a question that names no known metric.** It also refuses on listed words such as "churn", "forecast" or "delete". Limit: this is exact word matching. "Revenue from our customers" returns total revenue, although "customer" is on the list. With the model planner on, a refusal from the model is accepted, and its reason is shown unchecked.
- **A test fails when the evaluation drops below 90%.** Limit: it scores the rule planner, not the model, and one miss in 16 still passes. Expected rows come from the same query builder, so a wrong formula can still pass it.

![The refusal of a churn question, with nothing run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agentic-semantic-layer-analyst/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> R[Rule planner]
  A -.->|optional| M[Model gateway]
  R --> V[Validate the plan]
  M --> V
  M -.->|no JSON back| R
  V -->|unknown name| R
  V -->|refusal| K
  V --> C[Semantic layer builds SQL]
  C --> D[(SQLite in memory)]
  D --> K[Answer and checks]
  K --> B
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory, filled from a fixed seed |
| Model | Optional; the server calls a chat-completions gateway at `LLM_GATEWAY_URL` and sends no key |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer, and Node 20 or newer.

```bash
cd projects/agentic-semantic-layer-analyst
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm install && npm run build && cd ..
python3 -m pytest -q
PYTHONPATH=src uvicorn semanticagent.api:app --port 8080
```

Then open http://localhost:8080. To turn on **Let a model plan the call**, set `LLM_GATEWAY_URL` before the last command, then tick the box.

## Technical details

- **Privacy:** questions are not stored by the app. When the model option is on, the question and the visitor's address go to the gateway.
- **Limits:** a question is 3 to 300 characters. Grouped results stop at 50 rows. The chart draws the first 12 rows. The model call has a 25 second network timeout.
- **Planner reach:** the rules read only one word after "by", "per", "across", "each", "which" or "what", so "revenue by region and category" groups by region only. "revenue by month" returns total revenue. Rankings and comparisons can add a grouping of their own.
- **Data:** one `sales` table.
- **Not included:** sign-in, saved history, a connection to a real warehouse, and an evaluation of the model planner.
