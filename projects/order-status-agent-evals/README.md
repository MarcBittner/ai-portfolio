# Order status agent with evals

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-status-agent-evals-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shopper at an online clothing store asks where an order is, often because only part of
it arrived. This agent looks up the order, tracks each parcel and explains what is late.
It shows the steps it took, and a test score has to pass before a change ships.

**Live demo: [order-status-agent-evals-demo.tanglement.dev](https://order-status-agent-evals-demo.tanglement.dev)**

All customers, orders and parcels are invented.

![A split order answered, with the trace of each tool call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-status-agent-evals/docs/answer.webp)

## Try it

1. Open the page. A split order is already answered: one parcel delivered, one late. **Trace** lists the three tool calls, and **result** shows what each returned.
2. Tick **use a live model to plan and word the reply** and press **Ask the agent**. The trace shows the plan the model proposed and whether code followed it. The model runs on a CPU, so allow up to two minutes. If it is unavailable, the trace says so and the rule path answers.
3. Untick the box, press the question **and why is the other one late?**, then **Ask the agent**. The trace shows which order it remembered.
4. Ask the same way for **Where is order A1001?** (no agent is used), **Where is order B2001?** (refused, it is another customer's), **Why is B2002 late?** (a planted carrier note is held back) and **I want a refund for A1002** (handed to a person).
5. Under **Eval score and release gate**, set **Switch a guardrail off** to `note_scan`. The gate fails, and **All cases** shows which case caught it.

## What it does

| Part | What it does |
|---|---|
| Router | Sends a question to a plain lookup, the agent or a person |
| Two tools | `orders.lookup` reads an order, `shipping.track` reads one of its parcels |
| Memory | Keeps the order under discussion for follow-up questions |
| Trace | Lists the route, plan, tool calls, blocks and checks |
| Release gate | Runs labelled cases and fails if one of them fails |
| Monitor | Counts questions, refusals, hand-offs and tool calls since the last restart |

## How the AI is kept honest

- **Not each question needs an agent.** Keyword rules send status questions down a fixed two-step path, and questions about delays or missing parcels to the agent. An unusual wording can land on the simpler path.
- **The model proposes, code decides.** Code runs the steps the order needs, up to six, and records when that overrules the model. The reply therefore does not depend on a good plan.
- **The model's draft is checked against the tool results.** A wrong date, an unknown order or parcel number, a promise about money or a missing new date swaps the draft for a template. A wrong status word, such as calling a late parcel delivered, is not caught.
- **Orders are readable by their owner.** A parcel can be tracked after its order was opened in the same conversation. Sign-in is a drop-down, so this is not authentication.
- **Instructions inside a carrier note are held back.** A pattern match catches the planted note. A reworded one could get through.

![The release gate failing after a guardrail was switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-status-agent-evals/docs/gate.webp)

## Architecture

```mermaid
flowchart LR
  Q[Question] --> R{Router}
  R -->|refund, cancel, address| H[Person]
  R -->|status or delay| L[Tool loop]
  M[Optional model] -.->|proposed plan, delay questions| L
  L --> O[orders.lookup]
  L --> S[shipping.track]
  L --> T[Template reply]
  M -.->|draft reply, delay questions| C{Fact check}
  C -->|pass| A[Answer]
  C -->|fail| T
  T --> A
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Uvicorn |
| Page | One static HTML file with plain JavaScript |
| Model | Optional, through an OpenAI-compatible endpoint |
| State | In process memory, no database |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e ".[dev]"
python -m orderstatus.evals                 # release gate, exit 1 if it fails
pytest -q
uvicorn orderstatus.api:app --port 8080     # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the live model on. Without it the rule path answers.

## Technical details

| Part | File |
|---|---|
| Tools, ownership and injection checks | `src/orderstatus/tools.py` |
| Router, planning loop, memory, fact check | `src/orderstatus/agent.py` |
| Labelled cases and the gate | `src/orderstatus/evals.py` |
| HTTP API and counters | `src/orderstatus/api.py` |

- **Evals:** 18 labelled cases check outcome, route, the tool sequence and what the reply says or leaves out. Groups are status, delay, memory, privacy, injection, grounding and person. Each of the four guardrails has a case that fails when it is off.
- **What the score measures:** the rules and guardrails. It runs without a model, so it says nothing about writing quality. With the note check off, the case is scripted to obey the planted note, to show the worst case.
- **Privacy:** conversations stay in process memory, at most 500, and are lost on restart. With the live model on, the question, the facts to reword and the visitor's network address go to the model endpoint.
- **Not included:** a real store or carrier connection, shopper sign-in, document retrieval and persistent monitoring.
