# A lab that measures what many AI agents find, and at what cost

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-swarm-map-reduce-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A finance team wants to know whether splitting an expense audit among hundreds of AI agents
finds more, and what each real finding costs. This lab runs four ways of doing it and scores them.

**Live demo: [agent-swarm-map-reduce-lab.demo.tanglement.ai](https://agent-swarm-map-reduce-lab.demo.tanglement.ai)**

The ledger, people and merchants are invented. The worker agents are simulated.

![The full strategy run, with scores and a table of waves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-swarm-map-reduce-lab/docs/main.webp)

## Try it

1. Open the page. It runs the fourth strategy on 6,329 expense lines. You see precision (how many flags are right), recall (how many violations were found) and "stopped early after wave 5".
2. Press **Swarm of small agents, any flag counts**. Precision falls to 0.289, and most duplicate charges and split purchases are missed.
3. Press **Compare all four (3 ledgers each)**. A table shows the average of each strategy and whether the pass checks hold.
4. Press **Adjudicate 3 disputed findings**. A real model is asked for violation or ok on three lines, shown next to the rule's answer. Then press **Write the summary**.

A shared model answers step 4, so it can be slow, wrong or unavailable.

## What it does

| Part of the page | What it does |
|---|---|
| Run a strategy | Scores one strategy, with waves, class counts, misses and false alarms |
| Compare all strategies | Averages four strategies over three ledgers and applies pass checks |
| Ask a real model about three disputed findings | Gets a second opinion on lines that a single agent flagged |
| Write the summary | Asks the model for at most two sentences on which strategy did best |

The four strategies are: large agents on consecutive slices; small agents where one flag is enough; small agents split by employee that vote; and the full version with up to eight waves and a large checking step.

## How the AI is kept honest

- **Code decides what counts as a violation.** Four rules define duplicate charges, split purchases, restricted merchants and meals over the cap. Each score compares a strategy with their output.
- **The swarm is a simulation, and it reads the answer key.** Workers and the checking step are seeded coin tosses weighted by stated accuracy rates. The results show how the orchestration behaves under those assumptions, not how a real model performs.
- **A real violation is found only if one slice holds the proof.** A duplicate or split purchase needs its proving lines in the same slice. Splitting by employee keeps their lines together, up to 70 lines; a longer history is cut.
- **The full strategy stops on a written rule.** From the third wave, it stops when newly confirmed lines (flagged twice or more) are under 8% of the confirmed total, or none are confirmed. It runs at most eight waves. Cost and time are modelled from a price table.

![The comparison of four strategies with the pass checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-swarm-map-reduce-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Seeded ledger] --> K[Policy rules: answer key]
  D --> O[Orchestrator: slices, waves, votes]
  O --> W[Simulated workers and checker]
  K --> W
  W --> R[Scores]
  K --> R
  R --> A[FastAPI app] --> P[Page]
  A -.->|disputed lines and summary| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Fan-out | `asyncio`, at most 64 agents at a time in a wave |
| Page | One static HTML file with inline script |
| Models | Simulated workers; a gateway set by `LLM_GATEWAY_URL` for opinions and the summary |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and network access to install packages.

```bash
cd projects/agent-swarm-map-reduce-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m swarm.evaluate   # rewrites eval-report.md, exits 1 if a check fails
uvicorn swarm.api:app --port 8070
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` without a key to enable step 4.

## Technical details

- **Privacy:** the page takes no typed text. A gateway receives instructions, invented ledger lines or scores, and a caller address taken from the request.
- **Ledger:** 6,000 ordinary lines plus planted violations and innocent look-alikes, such as approved dinners and monthly subscriptions. 120 employees, 60 days.
- **Disputed lines:** for a real violation, the model also gets up to two other lines that prove it, taken from the answer key. A false alarm gets none, so this is not a blind test.
- **Without a model:** with no gateway set, the page says no model answered.
- **Pass checks:** the full strategy must beat two others on F1 (precision and recall combined), reach 0.90 precision and recall, and cost less than large agents.
- **Limits:** one policy and one ledger shape, no messages between agents, no retries. The web app saves nothing to disk.
