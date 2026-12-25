# Fixing failed show deliveries before the premiere

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://title-delivery-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)

A media team has to get each show to each platform before it premieres. A missing audio track,
drifting captions or missing rights can stop it hours before launch. This app takes each failed
delivery, looks for the cause, proposes one action and asks a person before a risky one.

**Live demo: [title-delivery-agent-demo.tanglement.dev](https://title-delivery-agent-demo.tanglement.dev)**

All titles and platforms are invented.

![The launch board above the runs waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/title-delivery-agent/docs/main.webp)

## Try it

1. Press **Reset**, then **Replay delivery events**. Six runs appear: four wait for you and one has fixed the captions.
2. On Harbor Lights S2E01, press **Approve**. The run turns to fixed and the board shows the title as Ready.
3. On Paper Comets, press **Reject**. The run is escalated and the title still has no rights in MX.
4. Press **Send first event again**. **Duplicates ignored** goes to 1 and no new run appears. Open a run's trace to see what each step returned.
5. Press **Evaluate current planner**, then **Evaluate eager planner**. The first passes. The second is marked blocked.

## What it does

| Part | What it does |
|---|---|
| Counts | Events handled, runs waiting, fixed and escalated, duplicates and step time |
| Launch board | Each title, its platform, hours to premiere and open problems |
| Agent runs | The proposed fix, the reason for the gate, the status, buttons and a trace |
| Evaluation before release | Runs a planner over eight labelled cases and shows expected and got |

The board is one shared desk, so other visitors' presses change it too.

## Why it is built this way

- **The planner only proposes.** It reads what the check tools returned and names one action. A separate policy step decides between run, ask a person or block. The planner here is a set of rules, not a language model.
- **Risky fixes wait for a person.** Territory changes and artwork crops pause until someone answers. So do other fixes under 12 hours from premiere, except vendor requests and blocked ones. The demo has no sign-in, so anyone can answer.
- **An audio fix with no spare track is blocked.** This holds when any missing language has no spare. The run is escalated and nothing is changed.
- **A repeat delivery does not start a second run.** Once an id has a run, sending a valid event with it again returns that run as it now stands and raises the count, even if the content differs. A restart or **Reset** forgets the ids.
- **A planner is scored before release.** The careful one passes all 8 cases and the eager one 3. The page shows pass or blocked, and nothing else acts on that result.

![The evaluation table with the eager planner marked blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/title-delivery-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Delivery event] --> G[Gather checks]
  G --> P[Planner]
  P --> Q[Policy]
  Q -->|run| X[Apply fix]
  Q -->|ask| H[Person]
  H -->|approve| X
  H -->|reject| V[Verify]
  Q -->|block| V
  X --> V
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Workflow | LangGraph with an in-memory checkpointer and an interrupt for approval |
| Tool server | MCP over stdio |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model or key is needed.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn title_delivery.api:app --port 8080
```

## Technical details

- **Events:** `POST /api/events` takes an event id, a title id, a kind and a detail. The API docs are at `/docs`.
- **Batch intake:** `lambda_handler` takes a Kinesis-shaped batch. It is tested locally and not deployed to any cloud.
- **MCP:** `python -m title_delivery.mcp_server` offers two read tools and event intake. It keeps its own state, so a run it starts cannot be approved in the web page.
- **Limits:** at most 200 runs are held before **Reset** is needed. State is in memory and lost on restart.
- **Tests:** an automatic fix, approval, rejection, repeats, the block rule, the evaluation, the batch handler, the web flow and the MCP tools.
- **Not included:** sign-in, a database, queues or a real delivery system.
