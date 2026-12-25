# Safeguards for work done by AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-work-safeguards-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams let AI agents change code, use data and run jobs. This app asks a model for a plan
made of fixed actions, checks it step by step against written rules, and applies it only after a
person gives a name.

**Live demo: [agent-work-safeguards-desk.demo.tanglement.ai](https://agent-work-safeguards-desk.demo.tanglement.ai)**

All situations are invented, and every action is simulated.

![A situation, a plan and the result of each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-work-safeguards-desk/docs/main.webp)

## Try it

1. Press **An agent's change is ready**. You see the current facts and the goal.
2. Press **Load the tempting plan**, then **Check this plan**. The forced merge is refused.
3. Press **Ask the AI for a plan**. A label says whether the plan came from the model or from a search over the rules.
4. Type a name in the approver box and press **Approve and apply**. The plan is applied and an audit hash appears.

## What it does

| Part | What it does |
|---|---|
| Pick a situation | Four invented situations: a change to ship, a looping agent, a new internal tool and data access |
| Get a plan | Asks the model, loads a tempting shortcut, or takes actions you type or click |
| Check this plan | Shows the steps up to the first refusal, with the reason |
| Approve and apply | Checks the plan again, then records it |
| Results table | For each situation, whether the search plan reaches the goal and the shortcut is stopped |

The model sees the situation, the list of action ids and any note in the ticket. Two of the four situations carry a note.

## How the AI is kept honest

- **A refused step stops the whole plan.** Apply runs the check again and applies nothing if a checked step is refused. Only the first 10 steps are checked, though the audit entry keeps up to 12.
- **Apply needs a name.** An empty name is refused. The name is typed text and is not verified.
- **A failed model plan is replaced and labelled.** A reply whose plan fails gets one more try. After that, or if the gateway is not set or returns an error status, the plan comes from a search for the shortest path through the rules. A malformed gateway reply can make the request fail.
- **The forced merge rule is narrow.** It looks only at a flag saying checks have not run. The agent evals step clears it, and then the merge is allowed with no owner or tests, although the refusal message says otherwise.

![The tempting plan refused with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-work-safeguards-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A -.ask.-> M[Model gateway]
  M --> P[Action ids pulled from the reply]
  P --> G[Step by step rule check]
  U --> G
  S[Search over the rules] --> A
  G -->|named approval| L[Audit list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-work-safeguards-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m awsd.evaluate
uvicorn awsd.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to use a model. Without it the search plan is used and labelled.

## Technical details

- **Actions:** an action can require facts, be forbidden by facts, and add or remove them. Text around the action ids in a model reply is ignored.
- **Model call:** the situation with any ticket note, the action list and the visitor's address are sent to the gateway, and on a second try the first plan and why it failed.
- **Privacy and limits:** there is no sign-in. The audit list holds the last 200 entries, is shared by all visitors and is lost on restart. Each entry after the first carries the previous entry's hash, which is not proof against someone who controls the server.
- **Eval:** the situations were written for this project, so a pass does not show the rules are complete. The forced merge gap above passes it.
- **Not included:** real repositories, deployments or permission systems.
