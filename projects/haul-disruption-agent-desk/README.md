# Haul disruption agent desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://haul-disruption-agent-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A shovel stops in an open pit mine, and the dispatcher has minutes to send its trucks elsewhere. An
agent collects the facts from the shift log, the fleet list, the blast schedule and the procedures,
and proposes a plan. Code checks both, and a person approves.

**Live demo: [haul-disruption-agent-desk-demo.tanglement.dev](https://haul-disruption-agent-desk-demo.tanglement.dev)**

The mine, people and procedures are invented.

![A plan for the trucks of a stopped shovel, next to two habits that break the clay limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/haul-disruption-agent-desk/docs/screenshot.png)

## Try it

1. Press **Ask the agent**. A plan appears next to two habits that break the clay limit. It puts 8,800 t of ore through the crusher by 15:40 and passes the check. Ramp B closes for the blast.
2. One log line is unclear, so the desk asks you. Press **Changes nothing**, then **Approve the plan** as **dispatcher**. It is refused: 5 trucks change place, and a dispatcher may move 3.
3. Press **Radio call: T02 tagged out**. The plan is now out of date. Press **Ask the agent again**, choose **shift supervisor** and approve. The order is recorded without T02.
4. Press **Reset sample data**. Under **Make something go wrong in the next run**, choose **The model invents facts** and ask again. Three made-up facts are refused, with reasons.
5. Choose **The agent stops after step 4** and press **Run again**, then **Resume**. The four finished steps are kept.

## What it does

| Part | What it does |
|---|---|
| The plan | Trucks per loading unit, tonnes, clay, road closures and the rule behind them |
| Shift log | The facts read from it, and a field for your own lines |
| What the agent did | Steps, results and refusals |
| How well is the log read? | Runs 20 labelled log lines through the reader and counts the results |

## How the AI is kept honest

- **The model reads, code plans.** The model picks the order of the tools and turns log lines into facts. Code tries the splits of trucks over the loading units, and a separate function checks the chosen plan. The limit: both use one simple haulage model, with fixed cycle times and no queues.
- **A fact needs its log line.** Line, equipment, state, time and quote are compared with the log. A quote that says something is back must name it. A line that names equipment but gives no fact goes to a person. The limit: a wrong "down" with a real quote gets through.
- **Repeated calls end the list.** Repeated and unknown tools are refused, the list ends after 8 calls, and forgotten tools are added. The limit: the model chooses once and does not react to results.
- **Silence counts as danger.** A tool gets 3 tries. If the blast schedule stays silent, Ramp B counts as closed for the whole window. The limit: only this tool can fail here.
- **Search does not decide which rule holds.** The old blast rule (300 m) ranks first in the search, but it is marked as superseded, so the 500 m rule is used. The limit: somebody must mark old revisions.

![Three invented facts refused, with the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/haul-disruption-agent-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[FastAPI]
  A --> D[desk.py: runs, answers, approval]
  D --> G[agent.py: steps and guards]
  G --> T[Shift log, fleet, blast schedule, procedures]
  G --> M[llm.py: model gateway, optional]
  M --> C[reading.py: checks each fact]
  C --> L[planning.py: plan and second check]
  G --> S[(SQLite journal)]
```

## Stack

| Layer | Choice |
|---|---|
| Agent and planner | Python 3.11, standard library |
| API | FastAPI, Uvicorn, Pydantic |
| Model call | httpx to a chat completions address, optional |
| Journal | SQLite |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/haul-disruption-agent-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn hauldesk.main:app --app-dir src --port 8080
```

Then open http://localhost:8080. For a model, set `LLM_GATEWAY_URL` first.

## Technical details

- **Without a model:** fixed rules read the log, and the page says so. They also take over when the model fails, and the step gives the reason. On the 20 labelled lines the rules get 9 right, put 11 to a person and get 0 wrong. Lines and rules were written together, so this is no forecast.
- **Scripted failures:** the invented facts and the repeated call are fixed replies, labelled as such.
- **Plan:** most ore, then most waste, then fewest moves, over the next 2 hours. Equipment that is down stays out until a newer line releases it.
- **Privacy:** crew names on a known list are taken out before a line goes to the model. Other names are not.
- **Storage:** one SQLite file in the temporary folder. It keeps the newest 200 visits.
- **Tests:** tonnes worked out by hand, random situations against the checker, each scripted failure, a restart mid-run, and a failing model.
- **Not included:** sign-in (you choose your role), a link to a real dispatch system, and memory between shifts.
