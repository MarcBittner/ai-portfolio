# One agent runtime for hospital pharmacy

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharmacy-agent-runtime-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A hospital pharmacy could use an assistant to spot missing controlled doses, to plan around
a drug shortage and to catch overcharges. Each needs the same safety rules. This demo runs
all three on one engine, so those rules are written once.

**Live demo: [pharmacy-agent-runtime-demo.tanglement.dev](https://pharmacy-agent-runtime-demo.tanglement.dev)**

All hospitals, staff and purchases are invented.

![A diversion review waiting for approval, with each tool call listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-agent-runtime/docs/main.webp)

## Try it

1. With Northfield Medical Center selected, press the button "Run diversion review". You see a summary, then each tool call, who chose it and what it returned.
2. Press the button "Approve: open a case for a pharmacist to review". The approval appears as the last row.
3. Press **Send a bad model reply**. The model reply asks the diversion agent to file a price dispute. The table shows the refusal and the run carries on.
4. Choose Lakeside Community Hospital and press the button "Run contract price check". That hospital has not enabled it, so nothing is read.
5. Press **Run release checks**. The page runs each agent at each hospital against three kinds of model behaviour.

## What it does

| Part | What it does |
|---|---|
| Diversion review | Finds the largest gap between doses removed and recorded |
| Shortage response | Compares days of stock with days until resupply |
| Contract price check | Lists purchase lines billed above contract |
| Shared tools | Shows each tool, who uses it and whether it needs approval |
| Release checks | Runs each agent with a silent, a reordering and a hostile model |

## How the AI is kept honest

- **The model suggests a tool and a gate decides.** A named tool is checked for hospital, agent, order and approval. The limit: when the model names a refused tool, or the call times out, the runtime takes the next step in its own order.
- **A change waits for a person.** The three filing tools run through the approval request. The limit: there is no sign-in, and filing is simulated.
- **A hospital that has not enabled an agent has nothing read.** The run stops before the first tool. The limit: hospitals and their records are fixed in code.
- **Code writes the summary from tool results.** A model can change the order of reads, not the figures. The limit: the shortage agent handles one drug.

![A refused tool request and the release checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-agent-runtime/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> A[FastAPI] --> E{Agent enabled here?}
  E -- no --> B[Blocked]
  E -- yes --> M[Model names a tool]
  M --> G{Gate allows it?}
  G -- yes --> T[Read tool]
  G -- no --> D[Runtime order] --> T
  T --> S[Summary by code] --> P[Person approves] --> F[Simulated filing]
```

## Stack

| Part | Used |
|---|---|
| Language | Python 3.11 or later, and TypeScript |
| Server | FastAPI and Uvicorn |
| Page | React 18, built with Vite |
| Data | In memory, no database |
| Model | Optional, through a chat completions gateway |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or later and Node with npm.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn rxruntime.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to let a model name the tools.

## Technical details

- **Agents.** Each is a declaration of a goal, the tools it may read, one action it may propose and a summary function.
- **Gate.** A tool is refused when the hospital has not enabled the agent, the tool is unknown or outside the agent's list, it already ran, a tool it needs has not run, or it changes records without approval.
- **Release checks.** Two hospitals, three agents and three model behaviours. They check which tools ran and where the run stopped, not the wording.
- **Model timeout.** The model call sets an 8 second network timeout. After no answer, the model is not asked again in that run.
- **API.** Interactive documentation is served at `/docs`.
- **Limits.** No sign-in and no real pharmacy feeds. The server keeps the last 200 runs, lost on restart.
- **Privacy.** With a gateway set, tool names and descriptions are sent to it, not records.
