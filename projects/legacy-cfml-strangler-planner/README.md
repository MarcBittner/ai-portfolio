# Migration Planner for an Old ColdFusion App

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legacy-cfml-strangler-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team replacing an old insurance enrollment system must know which pages hold card and
health data, and what to move when. This app reads the old code,
drafts the new version of one page and lays out a switch-over calendar.

**Live demo: [legacy-cfml-strangler-planner.demo.tanglement.ai](https://legacy-cfml-strangler-planner.demo.tanglement.ai)**

The system, its five modules and its traffic figures are invented.

![A card payment module with its scan findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-cfml-strangler-planner/docs/main.webp)

## Try it

1. Open the page. **Take a card payment** is selected. The scan marks card columns as PCI (card data) and one value built into the SQL.
2. Press **Port this module**. The card columns are removed, a processor token is bound in their place and the SQL is rewritten for Postgres.
3. Press **Ask the model for the query statement**. With no model set up, the panel says "No model answered" and shows the handler written by code.
4. Pick **Enroll a member** and press **Port this module**. It says "Not ported": the rules sit in a stored procedure.
5. Open **Cutover plan**. Set **Legacy nodes** to 8 and press **Build plan**: the load status turns from warn to ok. Then press **Draft the readiness note**.

## Screens

| Screen | What it does |
|---|---|
| Scan & port | Shows one module or pasted code, its findings, and a Node/TypeScript handler for one query when it can port it |
| Cutover plan | Orders the five modules into dated waves and checks peak load on the old servers |
| Eval | Shows scan accuracy on labelled snippets and how fixed model drafts were judged |

## How the AI is kept honest

An optional model is asked for one query line and a short note.

- **Findings and waves come from code.** Pattern matching, not a model, checks the source against a fixed list of tables and columns. Limit: a procedure name in single quotes is missed.
- **The sample payment module loses its card columns.** Porting `take_payment.cfm` removes the card number, expiry and security code and binds a token parameter. Limit: a pasted insert written another way, such as with bracketed column names or no column list, can keep card values. No payment processor is called.
- **A model's query line is screened before it is used.** For example, a draft without `pool.query`, with `${`, or with more than three lines of code is rejected. Limit: these are text checks. The SQL itself is not compared.
- **A readiness note is checked against the plan.** A note that does not cite the first wave in brackets is rejected. Limit: a figure spelled in words passes, as does a real figure in the wrong place.
- **Planned dates skip the enrollment freeze.** No wave lands from 1 November to 15 January, or on a Friday or weekend. Limit: holidays are not considered.

![A cutover plan with waves, dates and peak load](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-cfml-strangler-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[CFML source] --> C[Pattern scan]
  C --> P[SQL rewrite and handler]
  C --> W[Waves, dates and load]
  P -.-> M[Model gateway]
  M -.-> K[Draft check]
  W -.-> M
  M -.-> N[Note check]
  A --> C
```

ColdFusion (CFML) is an older web language.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Scan and rewrite | regular expressions in Python |
| Page | One HTML file with its own script |
| Model | Optional, over HTTP to the gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer and bash. No keys.

```bash
cd projects/legacy-cfml-strangler-planner
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open port 8091. The `eval` step rewrites `eval-report.md`.

## Technical details

- **Waves:** modules with no card data, health data or stored procedure go first, then health data, card data and stored procedures, busiest first within each. Card data outranks the other two. Each wave is planned 14 days after the last, then moved past blocked days.
- **Load:** peak requests per second are compared with nodes times capacity per node. Above 70 percent is warn and above 85 percent is page.
- **Fix first:** high-severity findings are listed to fix in place before any migration.
- **Privacy:** pasted code is not saved. With a gateway set, the rewritten SQL, its parameter names, plan facts and the visitor's address can be sent to it. Values typed into the SQL go along.
- **Limits:** pasted code is capped at 6,000 characters. A model reply with null content can cause a server error.
- **Data:** the eval uses 13 labelled snippets written apart from the sample modules, plus 9 fixed drafts.
- **Not included:** a real database, a payment processor, shadow reads or the cutover itself.
