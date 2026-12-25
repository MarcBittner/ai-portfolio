# Department agent hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://department-agent-hub-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company wants its departments to hand work to AI agents without losing control of
payments, contracts or confidential data. This app splits one goal into tasks, gives each to
a person's agent, waits for a person before paying, signing or sending, and logs each step.

**Live demo: [department-agent-hub-demo.tanglement.dev](https://department-agent-hub-demo.tanglement.dev)**

The company, people and data are invented. No model is called and no company system is connected.

![One goal split into tasks, two of them waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/department-agent-hub/docs/main.webp)

## Try it

1. On a freshly loaded page, press **Reset**, then **Break down goal**. Seven tasks appear. Internal work is done, and the deposit and the agreement wait for approval.
2. With **Acting as** on Raj Mehta, press **Approve** on the deposit. It is refused. Choose Lena Park and press **Approve** again: the deposit is paid.
3. Choose Sam Whitfield and approve the pilot agreement. Under **Approved models**, press **Switch off** on china-region: the customer email turns Blocked. Press **Switch on**.
4. Choose Mia Torres and approve the delivery schedule email. All seven tasks are done.
5. Press **Show the MCP reply for "Acting as"**, then **Check the chain** and **Test tampering on a copy**.

Visitors share one copy of the data.

## What it does

| Part of the page | What it does |
|---|---|
| Goal bar | Picks one of two goals, the customer region and the requester |
| Tasks | Owner, data level, model, status and the person needed |
| Approved models | Switch each model off or on; tasks ready to run are routed again |
| Agent reply | What one person's agent receives |
| Audit log | Chained rows, a CSV export and two chain checks |

## Why it is built this way

- **Payment, signing and external sends wait for a named role.** The person who asked for the goal cannot approve its steps. The limit: there is no sign-in, so anyone can claim to be any person.
- **The screen and the agent interface use the same decision code.** An approval through either is checked for role and requester. The limit: the agent interface can approve but not reject.
- **A task is routed to a switched-on model in its own region.** The model must be approved for the task's data level. Once its earlier steps are done, a task not yet done or rejected is blocked if no such model is on. The limit: finished tasks keep the model they used.
- **An agent reply leaves out other departments' records.** The limit: the web page shows the whole goal to any visitor.
- **The audit log is a chain of SHA-256 hashes.** Editing a row breaks the check. The limit: someone who rewrites the later hashes, or removes the last rows, is not caught.

![A task blocked after its region's model was switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/department-agent-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  P[Personal agent] -->|JSON-RPC| A
  A --> H[Hub: routing, rules, audit]
  C[Invented people, models and goals] --> H
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Agent interface | JSON-RPC subset of MCP at `/mcp` |
| State | In memory, no database |
| Page | HTML, CSS and JavaScript with no framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn agenthub.api:app --port 8080
```

Then open port 8080 on your own computer.

## Technical details

- **Agent interface:** it answers `initialize`, `tools/list` and `tools/call`, with the tools `list_my_tasks` and `approve_task`. It is not a full MCP server.
- **Data:** invented, held in memory, lost on restart. The audit log exports at `/api/audit.csv`.
- **Tests:** they cover approvals, the requester rule, routing by region and data level, department replies, the audit chain, and the web and agent interfaces.
- **Not included:** sign-in, model calls or connections to real systems.
