# Tool-using agent sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An agent answers a question by picking a tool, running it and reading the result. This demo
shows each of those steps, with a fixed rule planner or a language model choosing the tools.

**Live demo: [agent-sandbox.demo.tanglement.ai](https://agent-sandbox.demo.tanglement.ai)**

The sample questions are invented, and the knowledge base is five short facts written for this demo.

![The trace of a two step question, from date count to percentage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sandbox/docs/main.webp)

## Try it

1. Untick **LLM planner**, so the fixed rules choose the tools.
2. Press **Chain two tools**. The trace counts 31 days, then takes 20% of that and answers 6.2.
3. Press **Unit conversion**. One step turns 10 km into 6.213712 mi.
4. Press **Knowledge lookup**. A keyword search returns one sample fact.
5. Tick **LLM planner** and press **Chain two tools** again. A small model can pick wrong arguments. Some show as errors and some give a wrong answer.

## What it does

| Part | What it does |
|---|---|
| Agent console | Takes a question, with sample questions to click |
| Reasoning trace | Lists each step: the thought, the tool call and the observation |
| Available tools | Arithmetic, unit conversion, days between dates and a keyword search |
| Settings | Chooses the planner, routing mode, model name and theme |

## How the AI is kept honest

- **The calculator does not run code.** It walks the expression's syntax tree and allows numbers (including True and False), signs and six operators. A single exponent above 10,000 is refused, but stacked powers can still run for a very long time.
- **A model picks from a fixed list of four tools.** An unknown name does not run. A known tool can still be given the wrong values.
- **Schema checks cover one path.** With native tool calling, argument names and types are checked before a tool runs. The other model paths and the tool endpoint do not check types, and some wrong types return HTTP 500.
- **It needs no model.** When the server finds no model, the rule planner runs. A very long sum can still return HTTP 500, and the planner knows a few question shapes, so a two part question may get only one part answered.
- **Each loop is capped.** One model loop runs at most six tool steps. The cap limits steps, not how long one tool takes.

![A trace where a small model passes wrong arguments](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|question| A[FastAPI]
  A --> P[Rule planner]
  A --> M[Model providers]
  B -.->|local model| O[Ollama on your machine]
  O -.->|its choice| B
  B -.->|chosen tool| A
  A --> T[Four tools]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional: Ollama, Anthropic, OpenAI, OpenRouter or a gateway address |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. No key is needed.

```bash
cd projects/agent-sandbox
./run.sh setup
./run.sh test
./run.sh serve   # http://127.0.0.1:8004
```

## Technical details

- **Model paths:** native tool calling, a JSON plan from a model, fixed rules, and a loop the page can run with Ollama on your own machine. Some malformed model replies return HTTP 500.
- **Privacy:** with **LLM planner** ticked, your question can be sent to whichever model service the server is set up with. Do not type private data.
- **Spend:** there is no login and no rate limit. A server holding a paid key would pay for visitors' calls.
- **Data:** the search knows five facts written in the code. No database is used and questions are not saved by this app.
- **Interface:** `POST /run`, `POST /tool`, `GET /tools`, `GET /providers` and `GET /health`, besides the page and the framework's documentation pages.
- **Tests:** the suite runs without a model. Live checks are skipped unless switched on.
- **Not included:** tools that reach the network or change anything, memory between questions, and user accounts.
