# AI Workload Territory Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-workload-territory-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Someone who sells AI workloads on a data platform has a number to hit each quarter. This app
ranks the accounts, shows how much new pipeline is still needed, estimates what a sales play
would consume, and turns customer remarks into a ranked list for the product team.

**Live demo: [ai-workload-territory-planner-demo.tanglement.dev](https://ai-workload-territory-planner-demo.tanglement.dev)**

All companies, people and figures are invented.

![The territory screen of the planner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workload-territory-planner/docs/main.webp)

## Try it

1. Press **Reset sample data**. The top row shows a Q1 target of $420,000, open pipeline at 1.57x the gap against a goal of 3x, and $509,700 of new pipeline to create.
2. Press **Meridian Mutual**. With the preset price per credit, the document extraction play shows $192,200 a year. Press the "Move to Implementation" button: it is refused, because the security review and the Field CTO briefing are missing.
3. Tick **Security review passed** and **Field CTO briefed**, then press the same button again. The deal moves.
4. Press **Draft executive brief with AI**. A note to the sponsor appears, with a line saying where the text came from. A model can take a while.
5. Press **Customer needs**, choose Keystone Credit Union under **Account** and press **Read note**. Both sentences of the sample note are sorted, and the first is marked as a blocker. **Open product brief (Markdown)** gives the version to send to product.

## Screens

| Screen | What it does |
|---|---|
| Territory | Quarter figures, the ranked account list, pipeline by stage, and a panel with the target list and pipeline queries |
| Sales play | Fit, discovery questions, proof test, consumption estimate, deal ticks and the executive brief |
| Customer needs | Add a call note, read it, and see themes ranked by blocked pipeline |

## How the AI is kept honest

A model does one job here: drafting a short note to the customer. The rest is code and SQL.

- **Code checks the model's draft for text patterns before you see it.** For example, it looks for the company name and the exact estimate, and turns down the word "guarantee". The limit: patterns do not read meaning. "This cuts your costs" passes, though the page then says no added amounts or promises.
- **A failed draft is replaced by a standard template.** The template is also used when no endpoint is set or the connection is refused. The limit: some other failures, such as a reply in an unexpected shape, can make the request fail instead.
- **The API checks the deal's ticks when you move a stage.** A missing item is named and the move is turned down. At $150,000 a year or more, a move into Technical validation or later also needs a Field CTO briefing. The limit: the ticks are what the user says. Clearing one later, or raising the value, does not move the deal back.
- **The estimate is arithmetic, not a model.** You set volume and price per credit. Tokens per item and credit rates are fixed in the sample data. The limit: these are planning assumptions, and a new volume or price reaches the saved deal when you press **Put estimate in pipeline**.
- **Customer needs are sorted by keyword rules.** Each theme lists the customer sentences behind it, and a sentence with no match is shown as not sorted. The limit: the rules match letters, so "We are excited to start" lands under accuracy and trust, because "excited" contains "cite".

![The planner with a sales play open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workload-territory-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[plan.py: coverage, fit, sizing, gates]
  A --> D
  A --> N[needs.py: sorting rules]
  P --> D[(SQLite in memory)]
  N --> D
  A --> I[ai.py: draft and checks]
  I -.optional.-> M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Data | SQLite in memory, built from `schema.sql` |
| Page | HTML, CSS and plain JavaScript |
| Model | Optional endpoint at `LLM_GATEWAY_URL`, called at `/v1/chat/completions` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder. Without `LLM_GATEWAY_URL` the note comes from the template.

```bash
pip install -e ".[dev]"
pytest
uvicorn territoryplan.api:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **Model request:** it sends fixed writing instructions and the facts: a greeting word (the sponsor's first name, or "Hello"), the company, the play, its talking point, the estimate and the proof test. It sends no API key and no model name. A header carries the visitor's forwarded address, and is empty when there is none.
- **Data:** the database lives in memory. A restart or **Reset sample data** restores the samples, and visitors share it.
- **Call notes:** 10 to 2000 characters.
- **Tests:** the rules, the gates, the draft checks and the API.
- **Not included:** sign-in, a CRM connection, more than one seller or territory.
