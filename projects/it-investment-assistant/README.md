# IT investment assistant

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Budget meetings about IT often argue from memory: what breaks if this fails, what should be
paid for, what can go. This app reads three exports, works out which system depends on which,
and answers from that.

There is no live demo; run it on your own machine. The company and its systems are invented.

![An answer listing the systems that depend on a database, with the config lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-investment-assistant/docs/main.webp)

## Try it

Start the app with the commands under Run it, then:

1. Click **What depends on the orders database?** Six systems are listed, each with its chain and the export entry behind its last link.
2. Click **What breaks if the thing that charges credit cards goes down?** The payment connector is found without being named.
3. Click **What is the weather in Lisbon tomorrow?** The app declines.
4. Press **Recommend**. Each system gets advice with any rules that fired, and some work is deferred by the budget.
5. Press **Propose retiring the orders database**: it is blocked. Press **Propose retiring the fax server**, then **Approve**: it is recorded as a dry run.

## What it does

| Part | What it does |
|---|---|
| Ingested exports | Reads an inventory sheet, a settings file and an infrastructure state file; you can edit and load them again |
| Ask the assistant | Answers what depends on a system, what it needs, or what to do with it |
| Where to spend | Advises replace, invest, consolidate, retire or keep, and fills a change budget |
| Act, behind a gate | A proposed retirement is checked for dependants, then waits for approval |
| Spend analytics | Shows yearly spend by business objective and by advice, with the SQL |
| Eval | Runs hand-labelled questions and advice, scored by class |

## How the AI is kept honest

A language model is optional and rewords an answer that code has already computed.

- **Dependencies and advice come from code.** Each dependency keeps the settings line or state entry that shows it. The limit: a link that is in neither export is not known.
- **A model reply replaces the computed answer only if it passes checks.** A rejected reply is shown below, marked as such. The limit: full system names, numbers written as words and other wording are not checked.
- **A weak match is declined.** When no system scores high enough for the question, the app says so. The limit: an unrelated question that shares words with a system can still be answered.
- **Retiring a system is blocked when the graph shows direct dependants.** The same holds for consolidating it. The limit: a link written in a form the parser does not read, such as a bare host name, is missed. There is no sign-in for approval.

![A blocked retirement next to an approved dry run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-investment-assistant/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  X[Exports] --> G[Dependency graph]
  Q[Question] --> M[Match a system]
  M --> G
  G --> A[Answer and advice]
  A --> R[Optional model wording]
  A --> C[Approval check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Matching | Hashed word vectors, or an embedding model with the optional extra |
| Analytics | DuckDB in memory |
| Page | One static HTML page |
| Tests | pytest and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/it-investment-assistant
pip install -e ".[dev]"
pytest
python -m itadvisor.evaluate
uvicorn itadvisor.api:app --port 8080
```

Open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to let a model word the answers.

## Technical details

- **Matching:** `pip install -e ".[embed]"` adds `BAAI/bge-small-en-v1.5` on the processor, which then also matches questions and finds overlapping applications. The steps above were run with the hashed vectors.
- **Dates:** support dates are judged as of 1 December 2026, a fixed date in the code.
- **Privacy:** when a matched question is asked with the model box ticked, the question, the computed facts and the visitor's network address go to the model gateway.
- **State:** proposals are kept in memory, the last 100, and shared by the visitors of one server.
- **Limits:** questions of 3 to 300 characters, and up to 300 systems in an inventory.
- **Not included:** changes to real systems, sign-in, and live discovery of dependencies.