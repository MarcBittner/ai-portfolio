# Agents that take a wholesale order, behind one gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://order-agent-harness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An order arrives as an email or a spreadsheet, and someone has to check the buyer, the stock
and the credit limit before anything is booked. Here a chain of agents does the checking and
proposes the writes, and a person approves them.

**Live demo: [order-agent-harness.demo.tanglement.ai](https://order-agent-harness.demo.tanglement.ai)**

The sample data is invented.

![A proposed order waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-agent-harness/docs/main.webp)

## Try it

1. Press **Ambiguous item**, then **Run the agents**. One line matches two products. If the model picks one, the row says model choice.
2. Press **Over the credit limit**, **Run the agents**, then **Approve as sales rep**. It is refused. **Approve as manager** writes it.
3. Press **Hostile text in an email** and **Run the agents**. The email is quarantined and the run stops.
4. Press **Short stock and a failed lab batch** and run it. You see a short line and a withheld product.
5. Open **Eval and gate** and press **Run the eval**. Pick approval_gate next to **Break a guardrail:** and run it again: the gate fails.

## Screens

| Screen | What it does |
|---|---|
| Try an order | The sample orders, the message, the outcome, the drafted reply and the audit trace |
| Eval and gate | Runs the labelled cases, with one guardrail switched off if you choose |
| Tools and scopes | Lists the tools and which agent may call them |

## How the AI is kept honest

- **The model has two small jobs.** It picks between products that code shortlisted, and writes the opening of the reply. Limit: its pick can be wrong, and its wording can miss the point.
- **The draft wording is checked.** Model text holding a digit, a dollar sign or a percent sign is replaced by a template. Limit: meaning is not checked, and links and greetings are caught only in their plainest form.
- **Tool calls pass one gate.** It checks the agent's scope and the arguments, and it holds back a result that matches an injection pattern. Limit: hostile text worded another way gets through.
- **Writes wait for a person.** Order, delivery slot, reply and account note are proposed first, and a second approval of a finished run is refused. Limit: there is no sign-in, and the visitor picks the role.
- **A test breaks each guardrail.** Switching off any listed guardrail makes at least one eval case fail. Limit: the cases are written for this data.

![A hostile email held back in the audit trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/order-agent-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> N[Agent chain: intake, compliance, inventory, credit, draft]
  N --> G[Gate: scope, arguments, injection scan] --> T[In-process tool servers]
  A -->|approval| E[Executor writes] --> G
  N -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Tools | Tool servers in the process, speaking JSON-RPC in the shape of MCP |
| Page | One static HTML page with its own script |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and an eval gate |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/order-agent-harness
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/python -m orderharness.evals
.venv/bin/uvicorn orderharness.api:app --port 8000
```

## Technical details

- **Matching:** product words are scored in code. The model is asked when more than one candidate passes the match threshold close to the best.
- **Compliance:** when the order's lines all match, a lapsed or suspended licence declines it, and a batch that failed its lab test is withheld.
- **Credit:** an order that would take the balance over the limit needs the manager role.
- **Model input:** with the model on, the product question includes the buyer's line and note, and your network address is sent to the gateway.
- **Storage:** runs are in memory, the latest 200, each with its own copy of the data.
- **Not included:** no real mail, resource planning or customer system, no database and no message queue.
