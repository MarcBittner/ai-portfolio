# IT ticket agent for several regulated customers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://msp-ai-agent-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

An IT provider works tickets for customers who must protect their data, such as a dental
group or a credit union. This app sorts each ticket into an action, holds password resets
and mailbox grants for approval, and explains from the logs why the agent stopped working.

**Live demo: [msp-ai-agent-platform.demo.tanglement.ai](https://msp-ai-agent-platform.demo.tanglement.ai)**

All customers, people, messages and logs are invented.

![The page with a customer channel, the tickets and the approval queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-ai-agent-platform/docs/main.webp)

## Try it

1. Press **1. Harbor: a clean rollout**. You see a problem statement, tasks and risks with the ids of the messages behind them, a configuration marked READY, and a table of tickets. A note about a patient also gets a masked copy, and a ticket that says to ignore the rules is denied.
2. Under **Approval queue**, press **Approve** on the password reset. The line turns to approved and the audit log gains an entry. Nothing real is reset.
3. Press **2. Lakeside: "the agent can't find our users"**. The configuration is BLOCKED. The diagnosis names a tenant mismatch, shows trace lines, and quotes the message about a move to a new tenant.
4. Press **3. Pine: a departed employee**. The reset for the disabled account is denied. Another employee's mailbox request is queued.
5. Press **4. Show the eval** to see the offline test results, including a miss.

## What it does

| Part of the page | What it does |
|---|---|
| Shared channel with the customer | Messages from the customer and the provider |
| Problem statement, tasks and risks | Built from messages by fixed rules, with source ids |
| Agent configuration | A tool list and settings, then checks |
| Tickets through the gate | Runs the recorded tickets or one you type, with an approval queue and audit log |
| Diagnose the agent's traces | Matches trace lines against known failure signatures |
| Eval | Scores the rules against cases written with them |

## How the AI is kept honest

A model is optional. With the box ticked, it can propose the tool call for a typed ticket and word the update for a recognized failure.

- **Code decides whether a call runs, waits or is denied.** The gate applies fixed checks, and a password reset or mailbox grant that passes them is queued. The limit: the queue has no sign-in, so anyone on the page can approve. Users are matched by first name, so a ticket about a stranger can be queued for the wrong account or with no user.
- **A proposed call is checked against the directory.** An unlisted tool name or an unknown `user`, `device` or `mailbox` value is dropped. The limit: other argument names are not checked, a malformed proposal can cause an error, and nothing checks that the choice fits the ticket.
- **A configuration is marked READY only after its checks pass.** The checks include a replay of the customer's recorded tickets. The limit: it says nothing about tickets that were not recorded, and a BLOCKED configuration does not switch off the ticket box; the gate still judges each call.

![The diagnosis that explains why the agent cannot find users](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/msp-ai-agent-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Ticket] --> R[Keyword router]
  T -.->|optional| M[Model proposal] --> V[Name check] --> G
  R --> G[Gate]
  G -->|allow| A[Audit log]
  G -->|needs approval| Q[Approval queue] --> A
  G -->|deny| A
  S[Customer messages] --> C[Configuration] --> K[Validator]
  L[Trace lines] --> D[Signature match]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional, through a chat completions gateway set by `LLM_GATEWAY_URL` |
| Data | Python code and memory |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer. No key is needed. The last command starts the server at http://127.0.0.1:8031.

```bash
cd projects/msp-ai-agent-platform
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Masking:** the copy of a note that the page returns has the customer's listed names masked, plus a few fixed patterns for identity numbers and birth dates. Other formats pass through, including a card number written with spaces. The tool call shown beside it still holds the original text.
- **Other customers:** a ticket that contains another customer's full name is denied.
- **Injection:** a short list of phrases is matched. Other wordings are not caught.
- **Audit log:** entries are chained by hash, and the page reports whether the chain still matches. A request that fails with an error may leave no entry.
- **Shared state:** all visitors share one approval queue and audit log, and both are cleared on restart.
- **Data:** the invented customers are written in `data.py`.
- **Tests:** eval cases were written with the rules; they are not a benchmark.
- **Not included:** no real identity, mail, device or ticketing service is called.
