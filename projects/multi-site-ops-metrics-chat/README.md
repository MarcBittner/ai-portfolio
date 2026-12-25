# Operations metrics chat for a practice group

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://multi-site-ops-metrics-chat.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A manager of many dental practices wants a number without waiting for a report. They type
a question, and the app answers with a table from a fixed list of metrics, showing the
query it ran.

**Live demo: [multi-site-ops-metrics-chat.demo.tanglement.ai](https://multi-site-ops-metrics-chat.demo.tanglement.ai)**

The 65 practices in 8 states and their numbers are invented. The database has no patient
rows.

![A question answered as a table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-site-ops-metrics-chat/docs/main.webp)

## Try it

1. Press **Denials by state**. You get a table of states, then **How it was answered** shows the plan, the query and the metric's definition.
2. Press **Worst offices, one state**. It lists 5 Texas practices by no-show rate in August.
3. Press **Asks for patients (refused)**. It is refused, and the page says no model call was made.
4. Press **Own words (model helps)**. The keyword rules cannot read this wording, so it is answered only if a model returns a valid plan.
5. Press **Out of scope (abstains)**, then **Show evaluation**. With the model on, a model may still propose a metric for this question.

## What it does

| Part | What it does |
|---|---|
| Try a question | Sample buttons, a question box and a switch for the model |
| How it was answered | For an answer: who chose the plan, the query, the definition |
| Evaluation | 27 labelled questions, scored by class with no model |

The metrics include production, collections, no-show rate, claim denial rate, chair
time in use and overtime share.

## How the AI is kept honest

- **The model fills in a form, not a query.** It returns a plan of up to six fields, and code builds the SQL from fixed expressions with bound values. Limit: a valid plan can still misread the question.
- **A plan outside the list is rejected.** Unknown metrics and extra keys are rejected, and the rules' plan runs if it passes the same check. Limit: some wrong shapes, such as a metric given as a list, make the request fail.
- **The rules win a disagreement.** When the keyword rules make a valid plan and the model's differs, the rules' plan runs. Limit: the rules can be the one that is wrong.
- **Some patient and write requests stop before the model.** A short list of word patterns refuses them. Limit: "Which patients missed appointments?" is not caught: with the model on it reaches the model, and it gets a no-show figure.
- **Group ratios are total over total.** Denials are divided by claims across the group, not averaged per practice. Limit: large practices weigh more.

![A refused question about patients](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/multi-site-ops-metrics-chat/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[ask.py]
  K --> U[guard.py: refusals]
  K --> R[rules.py: keyword plan]
  K --> L[llm.py: model plan]
  K --> P[plan.py: check and query]
  P --> D[(SQLite in memory)]
  L -.optional.-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn, one static HTML page |
| Data | SQLite in memory, built at start from a fixed seed |
| AI | Optional chat-completions gateway, called with the standard library |
| Tests | pytest and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/multi-site-ops-metrics-chat
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m opsmetrics.evaluate   # exit 1 if a class misses the gate
uvicorn opsmetrics.api:app --port 8080   # open http://127.0.0.1:8080
```

For a model, set `LLM_GATEWAY_URL` to a gateway that accepts chat-completions requests.
The request sends no key and no model name.

## Technical details

- **Privacy:** with the model on and a gateway set, a question that passes the patterns is sent there with an address taken from the request. Do not type real names.
- **Write words:** a question containing a word such as "change" or "update" is refused, even if it only asks to read.
- **Without a model:** the rules make the plan, when they find a metric.
- **Evaluation:** 15 questions to answer, 7 to refuse and 5 to leave unanswered. The gate is 100% per class, on the rules path.
- **Data:** 10 metrics over eight months of monthly totals per practice.
- **Not included:** a connection to a real practice system.
