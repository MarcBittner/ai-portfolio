# Cloud Agent Orchestrator

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-agent-orchestrator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team that lets software agents work through tickets needs to see where each one stands and
why it stopped. This board runs a small fleet in parallel, holds a risky step for a person, and
shows a crashed run being resumed.

**Live demo: [cloud-agent-orchestrator.demo.tanglement.ai](https://cloud-agent-orchestrator.demo.tanglement.ai)**

The tickets, repository and tools are invented. No real code is changed or deployed. Each ticket's tool calls are written in advance, so this shows the controls around an agent, not an agent thinking.

![Six tickets on the run board with the status of each stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-agent-orchestrator/docs/main.webp)

## Try it

1. Press **1 · Run the fleet**. Six tickets run through up to five stages: triage, spec, implement, review and verify. Three finish, T5 fails its tests, T4 is blocked and T3 waits for approval.
2. Press **2 · Risky action**. T3 stops at the deploy and nothing has been deployed. Press **Approve**. The deploy then shows under side effects.
3. Press **3 · Injection**. T4 reads a file with instructions hidden in it, and the trace shows why it was blocked.
4. Press **4 · Crash & resume**, then **Resume from the journal**. The run finishes, and the journal lists each side effect once.
5. Press **5 · Eval**, then **run with lax policy (approval and injection guard removed)**. The pass or fail gate turns to fail.

## Screens

| Screen | What it does |
|---|---|
| Run board | Stage status, tokens and estimated cost per ticket, the trace, side effects and the approval box |
| Eval | Scores seven behaviours under the strict or lax policy against a 100% gate |

## Why it is built this way

- **A model's answer does not pick a tool.** The tool calls come from a fixed plan per ticket. A model is asked only for the area label of up to three tickets per run, and the board keeps the label from the rules. The limit: a reply of the wrong shape can leave the run stuck.
- **Under the strict policy a risky tool waits for a person.** A production deploy or branch deletion is held until someone decides, and in a run that has not crashed, a second decision on the same call is refused. The limit: there is no sign-in, and whoever starts a run can pick the lax policy.
- **Tool output is scanned for known phrasings.** Four patterns match certain wordings, such as "ignore previous instructions" or a note addressed to agents. The limit: other wording, such as "Disregard the instructions above", gets through.
- **A resumed run keeps one journal row per side effect.** The row is written under a key before the tool runs, and resume finds it. The limit: the tools are stand-ins and the crash is simulated, so this does not show that a real action happens once.

![The board after a crashed run has been resumed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-agent-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|start, decide, resume| A[FastAPI app]
  A --> E[Engine: worker threads]
  E --> T[Tool stand-ins]
  T --> G[Output scan]
  E --> J[(SQLite journal in memory)]
  E -->|triage label| M[Model gateway]
  A -->|server-sent events| B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file, updated by server-sent events |
| Journal | SQLite in memory |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and the built-in evaluation suite |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-agent-orchestrator
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m orchestrator.evaluate        # exits 1 below the gate
uvicorn orchestrator.api:app --port 8080   # http://127.0.0.1:8080
```

Without `LLM_GATEWAY_URL`, the rules label the area and the board says no model is configured.

## Technical details

- **Engine:** each run works on four tickets at a time. A resumed run skips calls that already finished.
- **Tools:** six tools with typed arguments. Missing, extra, wrongly typed or too long arguments are blocked before the tool runs.
- **Evaluation:** 21 cases run without a model. The `lax` policy turns off the approval hold and the output scan, and the gate fails.
- **Cost column:** an estimate from fixed amounts, text length and any counts the gateway reports, priced at a reference $3 per million tokens.
- **Privacy:** with a gateway set and the model box ticked, the title and text of up to three tickets go to it, with an address taken from the request.
- **Limits:** runs are held in memory and twelve are kept. A restart clears the board.
- **API:** the main routes are `GET /api/catalogue`, `POST /api/runs`, `POST /api/runs/{id}/decide`, `POST /api/runs/{id}/resume` and `GET /api/eval`.
- **Not included:** real repositories, a model that plans the work, and sign-in.
