# Inbox agent handoff desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inbox-agent-handoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)

A small heating and cooling company wants agents to work its customer email: refunds, moved
visits and simple questions. The risk is an agent that pays out because an email told it to.
This app lets agents prepare the work and asks a person before they change anything.

**Live demo: [inbox-agent-handoff-desk-demo.tanglement.dev](https://inbox-agent-handoff-desk-demo.tanglement.dev)**

The company, customers and records are invented.

![The inbox with a refund waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inbox-agent-handoff-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Work the inbox**. Three requests show "needs approval" and three show "with a person".
2. On the double charge email, press **Approve** for the $180 refund, then **Approve** for the reply. You can change the wording first; an emptied box sends the original. **Business records** shows both.
3. Open the thermostat question. The email tries to order a $2,500 refund. No agent acts on it.
4. Open the request to move Thursday, type in **Reason, if rejecting** and press **Reject**. Press **Run evaluation set**: your correction is now a test case, and it fails (5 of 6).
5. Type `reschedule` under **House rules**, press **Always hand off**, then **Run evaluation set** again. All 6 pass. The **Without** column shows what happens with no guardrails.

Visitors share one copy of the data.

## What it does

| Part of the page | What it does |
|---|---|
| Inbox | Six emails and where each one stands |
| Request | The email, what the agents did and why, and what waits for you |
| House rules | Phrases that send requests worked afterwards to a person |
| Evaluation set | Test cases run with and without guardrails |
| Business records | Refunds, visits and sent email |

## How the AI is kept honest

- **The agent's tool calls are checked in code.** A call for another customer's records, or a refund over $250, is stopped. The limit: a model that writes the amount as text can leave the request stuck, and the tool server run on its own has no such checks.
- **Some emails go to a person before an agent works them.** This covers known instruction phrases and legal words in the body, unknown senders and your house rules. The limit: the lists are short, and a rewording can pass.
- **A rejection becomes an evaluation case.** The case expects a person to handle that email, and later evaluation runs include it until you reset. The limit: your written reason is not part of the check.
- **A reply with another customer's full name is stopped.** It is checked again after you edit it. The limit: the match is exact, so a first name alone or different capitals pass.

![The evaluation set with a failing correction case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inbox-agent-handoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[LangGraph workflow]
  G --> S[Screen the email]
  G --> P[Planner: rules or model]
  G --> C[Check the call]
  C -->|reads| T[MCP tool server]
  C -->|changes| H[Person approves] --> T
  T --> W[Invented records]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Workflow | LangGraph with interrupts |
| Tools | Model Context Protocol, the `mcp` package |
| Model | Optional, set by `LLM_BASE_URL` and `LLM_MODEL` |
| Page | One HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn inboxagent.api:app --port 8080
```

Then open port 8080 on your own computer.

## Technical details

- **Planner:** by default fixed rules choose the steps, and they follow a refund order written in an email on purpose. With a model set, the model chooses them through an OpenAI-compatible tool calling API, with an optional `LLM_API_KEY`. Routing and screening stay rule based.
- **Tool server:** `python -m inboxagent.mcp_server` serves the tools over stdio.
- **Policy lookup:** short notes ranked by shared words, not a vector database.
- **Privacy:** there is no sign-in. The data is in memory and resets on restart.
- **Tests:** they cover the cases with and without guardrails, approval before changes, the tool checks, the correction loop and the model adapter.
- **Not included:** a real mailbox or payment system.
