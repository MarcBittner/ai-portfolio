# Workflow Automation Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://workflow-automation-finder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![MCP](https://img.shields.io/badge/MCP-server-555555)

People still do repetitive work by hand. This app reads a log of that work, picks a step to
automate, drafts code, checks its field mapping on saved examples and measures hours saved.

**Live demo: [workflow-automation-finder.demo.tanglement.ai](https://workflow-automation-finder.demo.tanglement.ai)**

All three customers, their logs, notes and messages are invented.

![Plan tab with the ranked work steps and the risks found in the notes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workflow-automation-finder/docs/main.webp)

## Try it

1. With **Northbound Freight** selected, press **Analyze**. One step is marked "automate", although chasing proof of delivery takes more hours. Risks are listed with the notes they came from.
2. Press **Generate**. The **Artefact** tab shows "status: ready", the learned field mapping, the handler code and a tool description.
3. Pick **Ridgeback Support** and press **Generate**. The status is "blocked".
4. Press **Diagnose failures**. The **Validation** tab shows 4 of 10 saved messages failing because a field moved, then a patch that passes.
5. Press **Measure payoff**. A weekly chart shows human hours before and after go-live, with the verdict "partly paid off".

## What it does

| Part | What it shows |
|---|---|
| Plan | Each manual step with hours per week, how often it ends the same way, and risks |
| Artefact | Learned mapping, webhook handler code and MCP tool description |
| Validation | Saved messages replayed through the mapping, and the diagnosis |
| Payoff | Human hours per week, before and after |
| Eval | Scores for ranking, injected faults and notes |
| Agent trace | The tools called, their inputs and timings |
| Connect (MCP) | How to connect your own MCP client |

## How the AI is kept honest

- **Code ranks the work, not a model.** A step qualifies when a webhook, a message one system sends another, carries its input, and at least 85% of cases end the same way. A wrong log gives a wrong ranking.
- **The ready mark comes from the validator.** Code checks each saved signature and compares mapped fields with expected records. It tests the mapping, not the handler code, which keeps the old mapping after a diagnosis. A tool-choosing model could validate a different mapping.
- **A patch is offered after a replay passes.** The diagnosis tries one change for the most common failure, a new field rule or an extra signature header, then replays the saved messages. When it has no change to try, it replays the old mapping. If two mapped fields are renamed, one run does not repair them.
- **Gateway wording is checked for numbers.** The check compares the digits in the gateway's wording with those in the computed summary, ignoring commas. Number words, the symbol ½, or a right number used wrongly get through. If a tool-choosing model calls no tools, its answer is shown without this check.
- **It works without a model.** A rule-based planner chooses the tools and the summary comes from a template.

![Validation tab showing the moved field and the patched mapping](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/workflow-automation-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] --> A[FastAPI app]
  A --> L[Agent loop]
  L --> P[Rule planner or model]
  L -->|MCP client| S[MCP server with seven tools]
  X[Your MCP client] -->|/mcp| S
  S --> C[Ranking, notes search, validator, payoff]
  C --> D[Invented customers in Python]
  A -.optional.-> G[Model gateway for wording]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Uvicorn |
| Tools | MCP library for Python |
| Input checks | Pydantic, jsonschema |
| Page | One HTML file with inline script |
| AI | Optional: a model gateway for wording; Ollama, Anthropic or OpenRouter to choose tools |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or later and bash.

```bash
cd projects/workflow-automation-finder
./run.sh setup
./run.sh test
./run.sh eval
./run.sh demo    # three customers in the terminal, no model
./run.sh serve   # http://127.0.0.1:8041
```

## Technical details

- **Data:** handwritten customers, with logs and saved messages from fixed seeds. Each customer has eight weeks of log, with go-live in week five, and ten saved messages: six documented examples and four marked as captured from production.
- **Privacy:** send it no real secrets. With a gateway set, it receives the computed summary and a visitor id, taken from the `X-Forwarded-For` header or else the IP address. With a model choosing tools, that provider receives the task and tool results.
- **Limits:** an agent run makes at most eight tool calls. The web app refuses a declared body over 64 KB and a POST with no declared length. The `/mcp` endpoint asks for no login.
- **Generated handler:** a restart forgets seen message ids. Signatures are checked over re-encoded JSON, so a signature over indented JSON is refused.
- **Eval:** the top pick is right for the three customers, where "most hours" is right for none. Risk search finds notes with precision 1.0 and recall 0.91. The faults and labels were written for this data.
- **Not included:** a database, user accounts, real outside systems, or search by meaning.
