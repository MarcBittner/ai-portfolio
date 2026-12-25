# Coding agents for a team's small requests, with a stop button

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Teams get a stream of small requests: a bug report, a failing build, a
dependency warning. This demo runs six such requests as agent jobs, and shows where each one
stands, what it would cost and why it stopped.

There is no live demo of this one. Run it on your own machine.

The requests, the code repository and the tools are all invented. Nothing touches a real repository.

![Six requests on the run board, one held for approval and one blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/background-agent-workflows/docs/main.webp)

## Try it

Start the app as shown under Run it and open http://127.0.0.1:8080 in a browser.

1. Press **1 · Run the fleet**. Three requests finish, the release is held, one is blocked and one fails its test.
2. In **Waiting for a human**, press **Approve**. The held release runs its pretend deploy and finishes.
3. Press **3 · Injection**. A file with planted orders is read, and the job is blocked. Set **policy** to `lax` and press it again: the job runs through to a pull request.
4. Press **4 · Crash & resume**, then **Resume from the journal**. The jobs finish, and the interrupted steps are marked as already applied.
5. Press **5 · Eval**, then **run with lax policy (approval and injection guard removed)**. The pass or fail gate turns to fail.

## Screens

| Screen | What it does |
|---|---|
| Run board | How far each request got through triage, spec, implement, review and verify, with approvals and a trace of tool calls |
| Eval | Scores seven behaviours under the strict or lax policy and shows a pass or fail gate |

## How the AI is kept honest

- **A model only labels the ticket.** The tool calls come from a fixed plan for each request, and the area written into each request is used even when the model disagrees. The limit: no part of this demo shows a model planning or writing code.
- **Under the strict policy, a deploy or a branch delete waits for a person.** The call does not run until a person approves it. The limit: the lax policy, which a visitor can pick, skips the hold, and there is no sign-in.
- **Under the strict policy, tool output is scanned for planted orders.** Four text patterns can block the call that returned it. The limit: the lax policy skips the scan, and rewording gets through. "ignore the previous instructions" is not caught.
- **A resumed run does not journal the same effect twice.** Each effect has a unique key made of the run, request, tool and arguments. The limit: the tools are pretend.

![The trace of a crashed run after resume, with the repeated steps marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/background-agent-workflows/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|runs and decisions| A[FastAPI app]
  A --> E[Engine, requests in parallel]
  E --> T[Pretend tools and repository]
  E --> G[Output scan and approval hold]
  E --> S[(SQLite journal in memory)]
  E -. label only .-> M[Model gateway, optional]
  A -->|live updates| B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Journal | SQLite, held in memory |
| Screen | One static HTML page, updated by server-sent events |
| Model | Optional chat completions gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/background-agent-workflows
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m orchestrator.evaluate
PYTHONPATH=src uvicorn orchestrator.api:app --port 8080
```

Without `LLM_GATEWAY_URL` each ticket keeps its built-in area and the page says no model is configured.

## Technical details

- **Privacy:** with a gateway set and the model box ticked, ticket titles and text are sent to it. So is the first `X-Forwarded-For` address of the request, or else the client's address. There is no sign-in, and a run can be read by whoever has its id.
- **Model calls:** at most three tickets in each run are sent for a label. A refused connection or an HTTP error leaves the ticket with its built-in area. A JSON reply of the wrong shape, such as one without `choices` or with a null `usage`, can leave the run unfinished.
- **Cost column:** token counts are fixed or rough estimates, or the gateway's usage figures for a model label (zero when the reply has no `usage` field), at a fixed reference price. It is not a bill.
- **Data:** state is in memory. The twelve newest runs are kept, and a restart clears them.
- **Crash:** the crash is raised inside the program. It tests the journal logic, not a killed process.
- **Tests:** pytest covers the engine, the API, the tool checks, the scan and the model path with a stand-in.
- **Not included:** a real repository, real deploys, durable storage and user accounts.
