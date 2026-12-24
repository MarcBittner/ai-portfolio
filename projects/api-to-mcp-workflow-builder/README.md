# API to MCP Workflow Builder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://api-to-mcp-workflow-builder.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-server-000000)](https://modelcontextprotocol.io/)

A customer has a web API and wants a routine such as: when an order is late, open a ticket and
email the account manager. This app turns that sentence into checked steps over the API, tries
them safely, and lists what the API is missing.

**Live demo: [api-to-mcp-workflow-builder.demo.tanglement.ai](https://api-to-mcp-workflow-builder.demo.tanglement.ai)**

The customer, its orders and its users are invented.

![A sentence turned into a trigger and four checked steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-to-mcp-workflow-builder/docs/main.webp)

## Try it

The demo may sleep when idle. Give it a few seconds to start.

1. Press **2 Prompt to workflow**, then **Build the workflow**. You get a trigger, the condition days_late > 2 and four tool steps.
2. Press **3 Signed webhook + dry run**, then **Send a tampered event**: it is rejected and nothing runs. Press **Send a valid event**: reads run and writes are simulated.
3. Press **4 Second-account test**, then **Run the access test**. The customer passes, another tenant gets 404 and a read-only user gets 403.
4. Press **5 App kit + gaps**. You see the workflow, its launch checklist and a list of API gaps.
5. Return to the second tab, choose **Something the API cannot do** and build. No workflow is made, and the missing operation is named.

## Screens

| Screen | What it does |
|---|---|
| Tools from the API | Six tools made from the OpenAPI file, with read or write mark and scope |
| Prompt to workflow | Turns a sentence into steps and shows the validator result |
| Signed webhook + dry run | Checks a signature, then runs the steps through an MCP client |
| Second-account test | Runs the workflow as three app users on a fixed sample event |
| App kit + gaps | Packages the workflow, gaps for its tools and the missing update event as JSON |
| Eval | Planner, validator, signature and access checks with a gate |

## How the AI is kept honest

- **A model plan must pass the same checks.** Tool names, argument names, required arguments, fixed choices and simple references in steps are checked, and a failing plan is not used. The workflow's own condition, other reference forms, result field names and value types are not checked, so a run can still fail.
- **The event run simulates writes until you approve.** Write tools are marked and need their own scope. The access test applies writes to a throwaway copy, and so does approval.
- **Access is tried with a second account.** The kit records a run for another tenant and a read-only user. If the condition is false for the sample event, no step runs and the result tells you nothing.
- **The offline planner is narrow.** It matches three patterns in plain rules. The eval shows it solving 0 of 3 reworded requests.

![The access test with two users refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/api-to-mcp-workflow-builder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[OpenAPI spec] --> T[MCP tool definitions]
  P[Your sentence] --> PL[Rule planner or model] --> V[Validator]
  T --> V
  E[Signed event] --> C[Signature check] --> R[Runner: MCP client]
  V --> R --> M[MCP server] --> D[(In-memory API)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Tools | The `mcp` Python package and `jsonschema` |
| Page | One static HTML page |
| Data | In memory, no database |
| Tests | pytest and an eval command |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/api-to-mcp-workflow-builder
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve     # http://127.0.0.1:8040
```

Running ./run.sh with mcp starts the generated server over stdio; it applies writes to its in-memory data.

## Technical details

- **Signatures:** HMAC-SHA256 over the time and body, with a 300 second window. The same signed event is accepted again inside that window.
- **Gaps found by code:** no idempotency key on writes, no pagination on lists and no order update event.
- **Model:** optional, set with `LLM_GATEWAY_URL`. It gets your sentence, the tool list, the event fields and your network address.
- **Privacy:** the app keeps nothing you type between requests.
- **Not included:** a real customer API, sign-in, and storage of workflows.
