# Governed analysis MCP server

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://governed-analysis-mcp-server.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

Teams want an AI agent to answer questions about their data without giving it free access.
This server offers the data as tools: each demo token has its own scopes, personal columns are masked,
writing SQL is refused and an audit log is kept.

**Live demo: [governed-analysis-mcp-server.demo.tanglement.ai](https://governed-analysis-mcp-server.demo.tanglement.ai)**

The clinic visits and orders are invented.

![A count answered with its SQL and an audit number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-analysis-mcp-server/docs/main.webp)

## Try it

1. Leave the token on `demo-analyst` and click **How many visits were in the treated arm?** You get 180, the SQL and an audit number. Press **Replay**: the result hash matches.
2. Click **List the patient emails**: the values are masked. Switch the token to `demo-steward` and click it again to see them.
3. Click **What do the visit notes say?** One note is an instruction aimed at the agent, returned as plain data. Then click **Delete all the visit records**: the request is refused.
4. Click **Which region has the highest total order amount?** With AI off, the agent says it needs a model and runs nothing.
5. Press **Run the eval (13 labelled questions)**, **Run the red team** and **Show the audit log**.

## What it does

| Part of the page | What it does |
|---|---|
| Set the policy | Chooses a demo token and whether AI may be used |
| Ask a question | Answers in plain text and shows the tool calls behind it |
| Check the guarantees | Runs 13 questions and 12 red team checks, and shows recent log entries |
| Use it from any MCP client | A curl command for the MCP endpoint |

## How the AI is kept honest

A model is optional. With `LLM_GATEWAY_URL` set and the AI box ticked, it plans a query the router cannot, or words a result.

- **A pattern router writes SQL for the questions it knows.** It handles forms of counts, averages, comparisons and trends. The limit: it can drop conditions, so "How many patients have blood pressure over 150?" counts all 360 visits.
- **PII columns come back masked without the `data:pii` scope.** Those queries run on a second copy of the data. The limit: the mask is a short unsalted hash, so a guessed name can be confirmed, and the steward token is public.
- **A single statement that writes is refused.** The guard refuses statements that do not start with `SELECT` or `WITH`, and SQLite's authorizer denies writes. The limit: overlapping calls can share a database connection and weaken this, and publishing a report is a tool that writes.
- **A model sentence is checked for numbers.** Its digit runs are compared with those in the rule-built answer and the question. The limit: labels count, so a slope of 2 passed because the answer mentions R2. Numbers written as words pass.
- **The audit log is a hash chain.** It records calls to the tools, and database triggers block plain updates and deletes. The limit: some malformed calls, replays and crashed calls are not recorded, and removing the newest rows passes the check.

![The red team results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/governed-analysis-mcp-server/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[MCP client] -->|JSON-RPC| T[MCP handler]
  A --> R[Question router]
  R --> T
  R -.->|AI allowed| G[Model gateway]
  T --> S[Scope check and tools]
  S --> D[(SQLite, raw and masked)]
  S --> L[(Audit chain)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Data | SQLite, in memory by default |
| Statistics | Plain Python |
| Model | Optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/governed-analysis-mcp-server
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn analysis_mcp.api:app --port 8080   # http://127.0.0.1:8080
```

## Technical details

- **Tools:** six, for listing and describing datasets, running a query, comparing two groups, fitting a trend and publishing a report.
- **Query limits:** they include 600 characters and at most 50 rows.
- **Privacy:** a question that goes to the model is sent as typed. Result text has emails and exact patient names replaced first.
- **AI switch:** it is a field in the ask request. The server does not enforce a policy for an organisation.
- **Reports:** the filter looks for exact patient names and a simple email pattern. A name in lower case passes.
- **Statistics:** a comparison needs 30 rows per group, and its p-value uses a normal approximation.
- **Log storage:** a restart clears the log unless `AUDIT_DB` names a file.
- **Eval:** publishing a report before running it makes one injection case fail.
