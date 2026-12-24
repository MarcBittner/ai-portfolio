# Score how an agent got there, not only the answer

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent that answers correctly once may still wander on the way, or fail the next time. This
app runs a small agent through 30 tasks in several setups and scores the steps it took, the
estimated cost and whether it succeeds on each repeated run.

The tasks and facts are invented or simple arithmetic. There is no live demo, so run it on your own machine.

![A leaderboard of twelve setups ranked by repeat success](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-evals/docs/main.webp)

## Try it

1. Start the app with the commands under Run it and open the local page.
2. Leave **k seeded runs** at 5 and press **Run the 12-config comparison**. The top row is llm|steps8|rich with pass^k 0.900.
3. Click that row. A per-task table shows how many of the runs passed.
4. Click a task. Its steps are shown next to the expected path.

## What it does

| Part | What it does |
|---|---|
| Guided demo | Starts the comparison and shows recorded offline findings |
| Leaderboard | Ranks the setups; columns can be sorted |
| Reliability vs cost | Plots repeat success against estimated dollars per run |
| Engine diagnostics | Shows the provider order, whether Ollama answers, and whether Anthropic and OpenRouter keys are set |
| Per-task drill-down | Reruns a task without a live model and compares one run with the expected path |

## Why it is built this way

- **Repeat success is scored separately.** pass^k is the share of tasks solved on each of the k runs, so with 5 runs one lucky run does not count.
- **The path is judged, not only the answer.** Calls are compared with an expected path by tool and result, giving failed, repeated and extra calls and an F1 score.
- **Offline, the model is a seeded stand-in.** It follows the expected path and makes random mistakes, more with short tool descriptions. Its rows say nothing about a real model's ability.
- **Live model use is capped.** With a model reachable when a request arrives, one needing more than 24 live runs is refused. The page's live option runs two setups on four tasks.
- **Cost is an estimate.** Tokens are estimated from text length, about four characters each, at a fixed reference price.

![One task's run compared with its expected steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-evals/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[Bench]
  N --> L[Agent loop]
  L --> T[Four tools]
  L --> P[Rule, stand-in or live model planner]
  N --> M[Metrics]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, pydantic |
| Page | One static HTML file |
| AI | Seeded stand-in by default; a live model from Ollama, Anthropic, OpenRouter or a gateway on request |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-evals
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8040 in a browser.

## Technical details

- **Tasks:** arithmetic, unit conversion, date differences and fact lookup, each with an expected path and an answer checker.
- **Setups:** the default comparison crosses two planners, three step budgets (2, 4 or 8 tool calls) and two tool description styles.
- **Rule planner:** fixed text patterns. In the recorded run it leaves six tasks unsolved.
- **API:** `/suite`, `/run`, `/compare`, `/providers`, `/findings`, `/default-configs` and `/health`. A comparison takes up to 24 setups and up to 10 runs per task.
- **Time:** latency depends on the machine; with the offline planners the other scores repeat for the same seed.
- **Not included:** no real customer tasks and no database.
