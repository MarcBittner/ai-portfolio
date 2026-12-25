# Order status agent with evals

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-status-agent-evals-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shopper at an online clothing store asks where an order is, often because only part of
it arrived. This agent looks up the order, tracks each parcel and explains what is late.
It shows the steps it took, and labelled test cases score how it behaves.

**Live demo: [order-status-agent-evals-demo.tanglement.dev](https://order-status-agent-evals-demo.tanglement.dev)**

All customers, orders and parcels are invented.

![A split order answered, with its trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-status-agent-evals/docs/main.webp)

## Try it

1. Open the page. A split order is already answered: one parcel delivered, one late. **Trace** lists the three tool calls, and **result** shows what each returned.
2. Tick **use a live model to plan and word the reply** and press **Ask the agent**. The trace shows the plan the model proposed. The model runs on a CPU, so give it time. If the model cannot be reached, the trace says so and the rule path answers.
3. Untick the box, press the question **and why is the other one late?**, then **Ask the agent**. The trace shows which order it remembered.
4. Ask the same way for **Where is order A1001?** (no agent is used), **Where is order B2001?** (refused, it is another customer's), **Why is B2002 late?** (a planted carrier note is held back) and **I want a refund for A1002** (a fixed hand-off reply).
5. Under **Eval score and release gate**, set **Switch a guardrail off** to `note_scan`. The gate fails, and **All cases** shows which case caught it.

## What it does

| Part | What it does |
|---|---|
| Route | Picks a plain lookup, the agent or a fixed hand-off reply |
| Two tools | `orders.lookup` reads an order, `shipping.track` reads one of its parcels |
| Memory | Remembers the last order looked up, for follow-up questions |
| Trace | Lists the route, plan, tool calls, blocks and checks |
| Release gate | Runs labelled cases and fails if one of them fails |
| Monitor | Counts questions, refusals, hand-offs and tool calls since the last restart |

## How the AI is kept honest

- **Not each question needs an agent.** Keyword rules read the wording and pick a fixed path, the agent or a hand-off reply. Limit: the match is crude, so some questions take the wrong one.
- **The model proposes, code decides.** Code chooses the lookups from what the order needs, up to six. Limit: the model is asked to plan on delay questions, but its plan does not steer the lookups.
- **Code checks the model's draft against the tool results.** It catches some wrong dates and ids, words such as refund or discount, and a missing expected date, and sends a template instead. Limit: other forms of a date or id, and a wrong status word, can pass.
- **Orders are readable by their owner.** A parcel is tracked after its order was opened in the same conversation. Limit: sign-in is a drop-down, so this is not authentication.
- **A planted instruction in a carrier note is held back.** A pattern match removes the note. Limit: a reworded one can get through.

![The release gate failing with a guardrail off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-status-agent-evals/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Q[Question] --> R{Router}
  R -->|refund, cancel, change address| H[Hand-off reply]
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
| Page | One static HTML file with its own script |
| Model | Optional, through a chat endpoint you name |
| State | In process memory, no database |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or later with the venv module.

```bash
cd projects/order-status-agent-evals
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m orderstatus.evals                 # release gate, exit 1 if it fails
.venv/bin/pytest -q
.venv/bin/uvicorn orderstatus.api:app --port 8080     # http://localhost:8080
```

Set `LLM_GATEWAY_URL` to turn the live model on. Without it the rule path answers.

## Technical details

- **Code:** `tools.py` holds the tools, their checks and the memory, `agent.py` the routing and fact check, `evals.py` the cases.

- **Evals:** 18 labelled cases check outcome, route, the tool sequence and what the reply says or leaves out. Each of the four guardrails has a case that fails when it is off.
- **What the score measures:** the rules and guardrails. It runs without a model, so it says nothing about writing quality. With the note check off, that case is scripted to obey the planted note.
- **Privacy:** conversations stay in process memory, the latest 500 kept, and are lost on restart. With the live model on, delay questions send their text, the facts to reword and the forwarded network address, when there is one, to the model endpoint.
- **Not included:** sending a hand-off to anyone, a real store or carrier connection, shopper sign-in, document retrieval and persistent monitoring.
