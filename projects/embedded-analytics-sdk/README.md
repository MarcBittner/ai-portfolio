# Embedded Analytics SDK

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://embedded-analytics-sdk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A software company wants its customers to see reports about their own payments inside its
product. This demo is an embeddable widget for that: a customer types a question in plain English
and can get a chart, a table, a one-line summary and the database query that ran.

**Live demo: [embedded-analytics-sdk.demo.tanglement.ai](https://embedded-analytics-sdk.demo.tanglement.ai)**

The three payment companies and their transfers are invented.

![A question answered with a chart and a summary](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/embedded-analytics-sdk/docs/main.webp)

## Try it

1. On first load the question box holds "Failure rate by rail, last 30 days". Press **Ask**. You get a bar chart, a table and a summary. Open the line "SQL that ran" to read the query.
2. In the list on the left, press "Monthly volume", then **Pin to dashboard**.
3. Press "Top 5 customers by volume", then **Export CSV**.
4. Press "Show me the volume of every tenant". It is refused and no query is built.
5. Open the **Isolation** tab and press the buttons. An edited token and a missing token are both rejected.

## Screens

| Screen | What it does |
|---|---|
| Widget | Takes a question and shows the answer and pinned reports |
| Isolation | Tries to get another company's data, and compares the three companies |
| Eval | Scores the rules planner on 52 labelled questions |
| Embed, API, CLI | Shows how a host product would call the same engine |

## How the AI is kept honest

A model is optional. It turns a question into a small plan, and words the summary.

- **The model fills in a plan, and code writes the SQL.** The plan holds a measure, a grouping, filters, a number of days, an order and a limit. A plan with an unknown field is rejected. The limit: an allowed plan can still be the wrong one, and some bad replies give a server error.
- **Some questions are refused before a model is asked.** A pattern catches phrases such as "all tenants". The limit: it misses other wording, and the query still reads only the caller's rows.
- **A model sentence is checked before it is shown.** Code looks for numbers that are not in the report, and for the top item and value. The limit: these text checks can be fooled, and the meaning is not checked, so "lowest" said of the top item passes.

![A request for every company's data, refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/embedded-analytics-sdk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page with sdk.js] --> A[FastAPI app]
  A --> T[auth.py token]
  A --> E[engine.py]
  E --> P[planner.py rules]
  E -.->|optional| M[ai.py]
  M -.-> G[Model gateway]
  E --> S[spec.py compiler]
  S --> D[(SQLite in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory |
| Tokens | HMAC with `hashlib.sha256` |
| Widget | JavaScript with no framework, charts drawn as SVG |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/embedded-analytics-sdk
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8051
```

To use a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends no key and no model name.

## Technical details

- **Database:** one table. The connection allows reading it and blocks writes. "Last 30 days" counts back from June 30 2026, where the data ends.
- **Pinned reports:** the plan is stored, not the numbers, and it is run again on each read. A company holds up to 8, shared by its visitors and lost on restart.
- **Export:** the widget's CSV button uses the rules plan, so it can differ from an answer planned by a model, or fail when the rules have no plan.
- **Tokens:** they last one hour. The signing key is random for each process unless `TOKEN_SECRET` is set.
- **Eval:** the questions were written by the author of the planner, so it guards against regressions and says little about real users.
- **Privacy:** no sign-in. With a model, the question or the report rows go to that server, with the client address in web requests.
- **Tests:** they cover the planner, the plan checks, the engine, tokens, the API and the model checks.
- **Not included:** a React package, joins across tables, your own SQL and real data sources.
