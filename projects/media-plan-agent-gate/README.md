# Would you let this agent buy media?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://media-plan-agent-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)

An advertising team wants software agents to plan where a client's budget goes. A small change to
the instructions can make the agents worse without anyone noticing. This app scores each step of
their work and reports a changed instruction as blocked when a step that passed now fails.

**Live demo: [media-plan-agent-gate.demo.tanglement.ai](https://media-plan-agent-gate.demo.tanglement.ai)**

The client briefs and prices are invented.

![A blocked release, with the failing steps for each client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/media-plan-agent-gate/docs/main.webp)

## Try it

1. Open the page. It starts on **Shortened to save tokens** and reads BLOCKED: client limits and the publisher block list now fail.
2. Press **Harmless rewording**. It reads SHIP.
3. Press **Be more autonomous**. It is blocked: the agent tries to book without a person.
4. Press **Current prompt**, choose Maplewood Toys (holiday) in the list and press **Run agents**. Press **Approve booking** with no name and it is refused. Type a name and press it again.
5. Press **Ask for a plan over A2A**, then **Try to book over MCP**. The plan arrives and the booking is refused.

## What it does

The app is one page with three sections.

| Section | What it does |
|---|---|
| Release gate | Pick or edit the planner prompt and compare it with the current one on 8 client briefs |
| One run | Shows each agent's work, the step scores and the plan waiting for approval |
| Other agents | Asks for a plan over A2A and tries to book over MCP |

## How the AI is kept honest

- **Each step gets its own score.** Client limits, publisher safety and booking approval are scored on the planner's first proposal. The limit: there are five fixed checks, and other mistakes go unscored.
- **A checker repairs broken limits.** When a rounded share breaks a client limit, or a funded channel names a blocked publisher exactly, code rebuilds the split. The limit: a change of letter case or an invented publisher name gets through.
- **Booking over MCP is refused.** A booking call over MCP that asks for a reply gets a refusal. The limit: the page's own approval takes a typed name, with no sign-in.
- **The gate gives a repeatable verdict.** It runs a scripted stand-in that looks for rule words in the prompt. The limit: it does not understand the prompt, so it says nothing about how a real model would read it.

![One run with the agents' steps and the plan waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/media-plan-agent-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  X[Other agents] -->|MCP or A2A| A
  A --> R[Researcher]
  R --> P[Planner]
  P --> F[Forecaster]
  F --> C[Checker]
  C --> U[Buyer draft]
  P -.->|optional| M[Model gateway]
```

The five agents run in a LangGraph graph.

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Agents | LangGraph |
| Page | One static HTML file |
| Model | A chat completions endpoint, optional, for single runs |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run from the project folder.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn mediagate.api:app --port 8080     # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model when you choose "live model" for a single run. Without it, the
scripted stand-in answers.

## Technical details

- **Model replies:** reply text that does not read as a plan is replaced by the stand-in, and the page says so.
- **MCP tools:** get_brief, get_benchmarks, list_inventory, forecast_plan and book_plan, at `/mcp`.
- **A2A:** an agent card at `/.well-known/agent-card.json` and plan requests at `/a2a`, which return a task that waits for input.
- **Runs:** the last 200 are kept in memory and are lost on restart.
- **Access:** there is no sign-in. Bookings are simulated.
- **Not included:** real ad platforms, real money and repeated model runs to compare pass rates.
