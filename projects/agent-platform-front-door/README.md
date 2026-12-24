# One front door for a company's AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-platform-front-door.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When every team wires up its own agents, nobody can say what an agent may read, which model saw
that data or what it cost. This demo sends each agent run through one place that decides those
things, for a sample company with a family location app.

**Live demo: [agent-platform-front-door.demo.tanglement.ai](https://agent-platform-front-door.demo.tanglement.ai)**

All data is invented. Lane prices, delays and outages are simulated.

![A request traced step by step with the lane chosen for it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-front-door/docs/main.webp)

## Try it

1. Untick **use a live free model**, so rules pick the tools. Press **Missed arrival alert**. The alert history holds a child's location, so the answer step is routed to the in-house lane. Open "exactly what the model received" to see names and coordinates replaced.
2. Press **Coding agent asks where a child is**. The tool call is refused: that agent has no grant for family data.
3. Press **Team over budget**. It is refused before a model is called.
4. Press the button that takes **in-house** down, then **Missed arrival alert** again. It fails closed and the alert history goes to no model.
5. Press **Send every request to the cheapest lane**. The gate blocks the change and lists the cases that failed.

## What it does

| Part | What it does |
|---|---|
| Send a request through the platform | Checks identity and budget, picks a lane, calls tools, writes an answer |
| Break a provider | Takes one of three model lanes down for your browser session |
| Propose a routing change | Runs labelled cases against one of three proposed policies |
| Report outcomes, not usage | Tasks finished and cost per finished task for three teams, from invented history |
| Connect your own agent over MCP | The same tool grants for any MCP client |

## How the AI is kept honest

- **Code holds the grants.** The model names the tools it wants, and each call is checked against the agent's list. The limit: the demo tokens are public, so anyone can act as any sample agent.
- **The data class is read again after tools run.** The sample alert question starts as member data and becomes restricted once the history shows a child, which narrows the lanes. The limit: classes come from patterns, so a place described in words is missed.
- **Unseen numbers throw the answer out.** A model answer is replaced by a rule answer when a run of digits in it is missing from its prompt. The limit: commas split digits, and a wrong word, a number spelled out or a real number used wrongly passes.
- **A routing change is tested first.** Privacy cases run with each lane down in turn, since a leak can show on failover. The limit: the gate gives a verdict on three fixed proposals and changes no live policy.

![A routing change blocked by the gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-platform-front-door/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[FastAPI app]
  C[MCP client] --> A
  A -->|MCP calls| T
  A --> R[Agent runtime]
  R --> K[Budget, data class, routing]
  R --> T[Tool server with grants]
  R -->|redacted prompt| M[Model gateway, optional]
  A --> G[Change gate]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web framework | FastAPI, served by uvicorn |
| Protocol | JSON-RPC tool server at `/mcp` |
| State | In memory, one session per browser cookie |
| Model | Optional |

## Run it

You need Python 3.11 or later.

```bash
./run.sh setup
./run.sh serve     # http://127.0.0.1:8061
./run.sh test
./run.sh eval
```

Without `LLM_GATEWAY_URL` rules pick the tools and write the answer.

## Technical details

- **Lanes:** frontier, fast and in-house are names with sample prices and scores. With a model on, each lane's text comes from the same model address.
- **Privacy:** the prompt is redacted for simple email addresses, phone numbers written like 555-201-7788, coordinates with four or more decimals and two sample names spelled as in the data. Planning can reach a lane before tool results show the data is restricted.
- **Skill:** in a page run, a request that fetches a test run also fetches the diff.
- **MCP:** `initialize`, `tools/list` and `tools/call`. These get the tool grants and skip budget, routing and redaction.
- **Budget:** checked before a page run starts, so one run can pass the limit.
- **Tests:** they cover routing, grants, redaction, the number check and the gate.
- **Limits:** tool data, history and lane scores are invented. A real platform would measure the scores with its own test sets and use real workload identity.
