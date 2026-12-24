# Purchasing answers desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://purchasing-answers-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
![Qwen2.5 3B](https://img.shields.io/badge/model-Qwen2.5_3B-615CED)

Research labs buy reagents, consumables and equipment from many suppliers. Their teams ask what
was spent, what was saved and why an order is late, and two reports often give two answers. This
desk gives each number one definition, checks each morning's data before using it, and answers
questions in plain English.

**Live demo: [purchasing-answers-desk-demo.tanglement.dev](https://purchasing-answers-desk-demo.tanglement.dev)**

All labs, suppliers, orders and tickets are invented. The first visit after a quiet spell can take about a minute.

![Spend by supplier answered from a plain English question](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purchasing-answers-desk/docs/answer.png)

## Try it

1. Press **What did we spend on antibodies last quarter?** The total and a weekly table appear. Open **What the agent did** to see the tool call and the SQL.
2. Press **Why are Helix orders delayed?** The desk counts matching support tickets by topic and lists the closest notes.
3. Set **Signed in as** to **Support desk** and press the antibodies question again. It is denied, because that role cannot see money.
4. Under **Morning load** choose **Supplier catalog sends one supplier's prices in cents**, then press **Run load and checks**. **Prices** fails and the banner reads **Held**.
5. Press **Run accuracy tests**, then **Ask for spend by supplier** under **AI assistant connection (MCP)**.

## Screens

The app is one page.

| Part | What it does |
|---|---|
| Question box | A number or a ticket search from plain English, limited by role |
| Morning load | Loads a good or a broken feed, runs the data checks, publishes or holds |
| Definitions | The seven numbers and what each means |
| Accuracy tests | Seventeen questions with known outcomes |
| AI assistant connection | The same numbers through a Model Context Protocol server |
| After release | Counts of answered, refused and denied questions, and the median time |

## How the AI is kept honest

- **The model picks a tool and does no arithmetic.** It returns a small JSON object that code checks against the defined numbers and splits. It can still pick the wrong defined number, so the page shows what it picked.
- **Words are tried before the model.** A question that names a defined number is read by code. The model reads the rest, and it is a small one on a CPU, so a first answer can take most of a minute. If it takes longer than 45 seconds, the desk says it has no answer.
- **The role is applied below the screens.** One function adds the lab filter and refuses hidden numbers for the page and the MCP server. The demo lets you choose the role, so this shows the limits and not sign-in.
- **A failed load is held.** Numbers and tickets are published when all checks pass. The checks cover the faults listed here and will miss others.
- **Tests add up the raw rows themselves.** Expected totals are computed in Python from the feed rows, so a wrong definition fails. They cover the seventeen listed questions only.

![The accuracy tests after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purchasing-answers-desk/docs/tests.png)

## Architecture

```mermaid
flowchart LR
  F[Purchasing, finance, catalog, account and support feeds] --> M[dbt models] --> C{dbt tests}
  C -->|pass| P[(Published tables in DuckDB)]
  Q[Question] --> A[Agent] -.->|unread question| L[Model]
  A --> S[semantic.yml and role limits] --> P
  X[AI assistant] -->|MCP| S
```

## Stack

| Layer | Choice |
|---|---|
| API and page | Python 3.11, FastAPI, one static HTML page |
| Data | dbt models and tests, run on DuckDB as a stand-in for a cloud warehouse |
| Definitions | `semantic.yml`, a small semantic layer read by each route |
| Agent | Tool routing with a versioned prompt, BM25 search over ticket notes |
| Model | Qwen2.5 3B through an OpenAI-compatible endpoint |
| Tests | pytest, including the official MCP client against a running server, and `dbt build` |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest
uvicorn purchasing.app:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to use a model. Without it, word matching reads each question.

To connect an assistant, point its MCP client at `/mcp` with the header `Authorization: Bearer demo-operations`, `demo-aster` or `demo-support`.

## Technical details

- **Privacy:** question text is not stored. With a model configured, a question the words cannot read is sent to it.
- **Tokens:** the three MCP tokens are public and fixed, because the data is invented.
- **MCP:** JSON replies over HTTP with `initialize`, `ping`, `tools/list` and `tools/call`. There is no server-sent stream or session.
- **Data:** 182 days of orders from a fixed seed. Data is in one local file and is rebuilt at each start.
- **Loads:** the image compiles the dbt project. The app runs that compiled SQL on each load.
- **Not included:** Snowflake or Cortex, a scheduler, user accounts, spend on model calls, and tracking of answer drift over time.
