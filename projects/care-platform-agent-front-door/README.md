# Care Platform Agent Front Door

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/care-platform-agent-front-door#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company running AI agents must control what each one reads, which model sees it and what it
costs. This app is one checkpoint for agent requests, shown for a made-up maker of software for
long-term care homes.

**Live demo: [not running, see Run it](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/care-platform-agent-front-door#run-it)**

All residents, teams, prices and history are invented.

![The front door after a request, with the checks it went through](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-platform-agent-front-door/docs/main.webp)

## Try it

Start the app (see Run it) and open port 8061. With no model set, rules answer.

1. Under **1. Send a request through the platform**, press **Missed care reminder**. The answer says the unit tablet lost its connection, with the checks below. Under the answer row, open **exactly what the model received**: the text that would be sent, with the resident's name replaced.
2. Press **Coding agent asks for a resident's medication**. The outcome is "blocked: tool grant". **Team over budget** gives "blocked: budget".
3. Under **2. Break a provider**, press the **Take down** button for the in-house lane, then **Missed care reminder** again. The outcome is "blocked: no lane".
4. Under **3. Propose a routing change**, press **Let the strongest hosted model see diagnoses and medication**. You see "Gate blocked this change", the failed cases and a **Decision record**.
5. Press **Show the scorecard** to compare teams and list your recent runs.

## What it does

| Part | What it does |
|---|---|
| Send a request | Runs your chosen agent through budget, lane choice and tool calls, showing the steps |
| Break a provider | Takes a model lane down for your browser session |
| Propose a routing change | Tests new rules and writes a decision record |
| Report outcomes, not usage | A made-up 30-day history per team, plus recent runs |
| Connect your own agent over MCP | A JSON-RPC tool server at `/mcp` with a token per agent |

## How the AI is kept honest

- **Tool grants are checked in code.** When planning, a model can only name tools, and the server checks the agent's grant list before a tool returns data. Limit: the demo tokens are public and the page lets you pick the agent, so this shows the check, not proof of identity.
- **The data class is read again after the tools answer.** A resident number can pull back a diagnosis, and the answer is then routed for the higher class. Limit: classes come from word patterns. "High blood sugar" is classed as internal.
- **With the in-house lane down, a run that fetched diagnoses or medication stops before the answer call.** Limit: the planning step has already run on another allowed lane with the redacted request. Lanes are also simulated.
- **A routing change is tested before it ships.** Labelled cases run first, and the privacy ones also run with each lane down in turn. Limit: it applies nothing, and the quality scores are fixed values in the code.
- **A model answer is checked for digits it was not given.** A new group of digits gets it thrown away. Limit: "twelve" passes, so does "60,600" when 60 and 600 were given, and so does a wrong sentence that reuses the right numbers.

![A request that fails closed when the in-house lane is down](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-platform-agent-front-door/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page or MCP client] --> A[FastAPI app]
  A --> R[Runtime]
  A --> G[Gate]
  A --> T[MCP tool server]
  R --> T
  T --> D[(Sample data)]
  R -.->|redacted prompt| M[Optional model]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| State | In memory, one set per browser cookie |
| Model | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and bash.

```bash
cd projects/care-platform-agent-front-door
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

To use a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends no key and no model name.

## Technical details

- **Privacy:** redaction replaces two sample names as capitalised, simple email addresses, phone numbers like 555-201-7788, codes like E11.9, the word diabetes and doses written like "insulin glargine 12 units". The resident number and "insulin check" go through. With a model address set, the app also sends the visitor's forwarded address, or else the session id, with each call.
- **Fallback:** with no address set, or nothing listening there, rules plan and answer. Some bad addresses and some badly shaped replies make the run fail with a server error.
- **Budget:** a team already at or over its budget is refused before a model is called. The run that crosses the limit still finishes. A new session starts again from the sample spend, and calls to `/mcp` are not budgeted.
- **Data:** sample records sit in the code.
- **State:** lost on restart, 500 sessions at most.
- **Tests:** they run with no model.
- **Not included:** real agent identity or a real in-house model.
