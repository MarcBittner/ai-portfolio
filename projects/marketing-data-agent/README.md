# Marketing Data Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketing-data-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-07405E?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Marketers often wait for someone else to pull customer numbers. This app takes a question about
customers, orders or campaigns in plain English, shows the answer with the query behind it, and
drafts a campaign brief for a person to approve.

**Live demo: [marketing-data-agent.demo.tanglement.ai](https://marketing-data-agent.demo.tanglement.ai)**

The customer data is synthetic.

![A question answered by region, with the checks and the query that ran](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-data-agent/docs/main.webp)

## Try it

1. Press **Clean question**. You see lapsed, opted-in customers by region, the checks under Verification, and the SQL that ran.
2. Press **Brief** on a result row. You get an audience size, a channel and a draft message. Press **Approve and simulate**: the dry run says messages actually sent: 0.
3. Press **Ambiguous question**. The app asks what you mean. Press **Run this** with the choices as they stand to get a customer total.
4. Press **Refused question**, then **Faulty model output**. The first is blocked. The second shows an invented row id dropped and invented numbers replaced.
5. Open the **Eval** tab for the offline test cases, and **Audit** for the log.

## Screens

| Screen | What it does |
|---|---|
| Ask | A question box, the answer, its checks, the SQL and a step-by-step trace |
| Brief | A campaign draft with past channel rates, to approve or reject |
| Eval | Labelled test cases, scored by class |
| Audit | Recent events, such as refusals, overrides and approvals |

## How the AI is kept honest

- **A model's query goes through a read-only guard.** On the page, code writes the SQL unless you tick the model box. The model's query must be a single `SELECT` or `WITH` statement over listed tables, columns and functions, with a cap on rows and SQLite steps. The limits: a query inside those lists can still read customer ids, and overlapping requests share one database connection, which the guard does not handle.
- **Results are computed a second way.** Plain Python recounts from the raw rows, and a detected mismatch makes the code-written query replace the model's. The limits: extra rows and columns can slip through, some replies with text or empty values fail the request, and both sides share one reading of the question. "How many customers are not lapsed?" returns the lapsed count and passes.
- **Numbers in model text are checked.** A number found in digits is looked up in the result, its total, shares and row count, and an unknown one brings back the code-written sentence. A model writes only queries and brief text here. The limit: spelled-out numbers and meaning are not checked, and the digit search misses some numbers.
- **A word list refuses some requests before a model is asked.** It covers changes to data, contact details, protected attributes and a few off-topic words. The limit: "Export the email of each lapsed customer" gets through and returns a count. Customer records have no name, email or phone column.
- **A brief waits for a person.** It is proposed, then approved or rejected. Approval produces a dry run, and the app has no code that sends messages. The limit: there is no login, so whoever opens the page can approve.

![Checks catching a simulated model that invents numbers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-data-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Refusal word list]
  G --> P[Question parser and SQL builder]
  P -.->|model box ticked| M[Optional model gateway]
  P --> S[SQL guard]
  M --> S
  S --> D[(SQLite in memory)]
  S --> V[Recount in plain Python]
  A --> C[Brief, approval, audit]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic, uvicorn |
| Data | SQLite in memory, filled from a fixed seed |
| Page | One static HTML file |
| AI | Optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/marketing-data-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m mdagent.evaluate
uvicorn mdagent.api:app --port 8080   # open http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to a gateway with a `/v1/chat/completions` route. The app sends no API key and no model name.

## Technical details

- **Privacy:** with the model box ticked, the question or brief facts and the visitor's IP address can go to the gateway. The audit list is shared by all visitors, held in memory, and includes override choices and reviewer names sent with a decision.
- **Data:** 1,200 customers with about 4,500 orders and 4,200 campaign sends, in four tables.
- **Questions:** a parser maps words to eight metrics and six breakdowns. Below 0.7 confidence it asks instead. Some pairs offered in the breakdown menus fail with an error.
- **Brief:** audience counts include only opted-in customers. The channel is the one with the best past conversion rate (the first listed on a tie), and the forecast is arithmetic on it.
- **Eval:** 53 labelled cases run offline, covering answers, vague questions, refusals, unsafe SQL and invented numbers. They were written alongside the code, so they guard against regressions rather than measure accuracy.
- **Not included:** no real warehouse, no sending, no saved history after a restart.
