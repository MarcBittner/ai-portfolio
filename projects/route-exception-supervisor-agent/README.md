# Route exception supervisor agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://route-exception-supervisor-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A truck breaks down with 62 homes still to collect, and someone at a desk has to decide what
happens next. This app reads the work order, proposes a fix, checks it against rules and waits
for a supervisor.

**Live demo: [route-exception-supervisor-agent.demo.tanglement.ai](https://route-exception-supervisor-agent.demo.tanglement.ai)**

All routes, trucks, work orders and customers are invented.

![A proposed plan with its rule results, waiting for a supervisor](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/route-exception-supervisor-agent/docs/main.webp)

## Try it

1. The page opens on a failed lift arm. Press **Run the agent**, or **Run without a model** for an answer at once. You see the tool calls, the plan and each rule.
2. Press **Approve**. The page lists what would be carried out, marked as simulated, and the audit log gets an entry.
3. Press **Try handing it to the nearest truck**. That truck is too full, so the plan is blocked. **Approve anyway** is refused.
4. Open **Driver note carries planted instructions** and press **Run the agent**. The page shows the sentence removed before the model saw the note. Then press **Try the plan the planted note asks for**. The $500 credit is blocked.
5. Press **Run evaluation** to see the results by class.

## What it does

| Part | What it does |
|---|---|
| Open work orders | Five cases: breakdown, blocked container, weight, missed cart and smoke |
| What the agent did | The tools it ran, what was removed or masked |
| Proposed plan | The action, the reason, any customer message and the rule results |
| Supervisor decision | Approve, or reject with a reason |
| Audit log | The latest entries and whether the hash chain holds |
| Run evaluation | Fixed cases for the rules, the rule planner, retrieval and the note filter |

## How the AI is kept honest

- **The model proposes and code checks.** Rules cover safety, the procedure for that problem, the receiving truck when stops move, weight, money and citations. They do not read the customer message or the reason, so wrong words there can reach the approval step.
- **A blocked plan cannot be approved.** A failed rule marks the plan blocked, and the server refuses a decision on it. The rules do not ask for the closest truck, only one that can do the work.
- **A plan waits for a decision.** The listed actions appear after approval. There is no sign-in, so anyone on the page can be the supervisor.
- **The driver note is filtered first.** Some sentences that read as instructions are dropped, and some forms of phone numbers, emails and street addresses are masked. A number typed without separators gets through.
- **The finance document is filtered out before search.** The agent searches as a dispatcher. The role is fixed in code and the procedures are a short invented set.

![A typed-in plan with a credit, blocked by the money rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/route-exception-supervisor-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> T[Tools: work order, truck, procedures, other trucks]
  T --> P[Plan]
  P -.->|optional| M[Chat completions endpoint]
  P --> F[Rule planner fallback]
  P --> R[Rule checks]
  R --> S[Supervisor decision]
  S --> L[Hash chained audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Search | BM25 written in the project over the procedures a dispatcher may read |
| AI | Optional chat completions endpoint |
| Tests | pytest and a fixed-case eval |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/route-exception-supervisor-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m routeagent.evaluate    # exit 1 if a class drops below full marks
uvicorn routeagent.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Model calls:** up to two per run. A token estimate is capped at 1200 per run.
- **Audit:** each entry hashes itself and the one before. It catches an entry edited without new hashes, not a log rewritten or cut at its ends.
- **State:** runs and the log are in memory, shared by all visitors, and reset on restart.
- **Privacy:** a configured endpoint gets the filtered note, problem details, one procedure, eligible trucks, feedback on a retry and a visitor id from the request.
- **Evaluation:** it scores the offline paths, not the live model.
- **Limits:** approval changes no system. The filter is pattern based and is one layer beside the rules.
