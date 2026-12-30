# Team agent harness desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-agent-harness-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Finance, Compliance and Partnerships teams often do the same checks by hand every day. This app
gives them one agent harness: each team has its own tools, code computes every figure, a failed
data check stops the answer and a person approves every action.

**Live demo: [team-agent-harness-desk.demo.tanglement.ai](https://team-agent-harness-desk.demo.tanglement.ai)**

All companies, people and payments are made up. State is in memory, one copy for each browser session.

## What you can do

- Ask as one of three teams: match payments to a bank file, list payments held for review, or draft partner fee statements.
- Approve or reject each proposed action. Only the owning team can, and only once.
- Make the bank file old and see the answer and the approval refused.
- Change your team's tolerance or review limit and rerun.
- Read the audit log and the usage counts for each team.

## MCP

`POST /mcp/{finance|compliance|partnerships}` speaks JSON-RPC (`initialize`, `tools/list`, `tools/call`).
It offers that team's tools with the same checks and log. It has no approve tool.
The team is chosen by the address: the demo has no sign-in.

## Model

Keyword rules pick the tool. On a host with a model gateway, a free hosted model can pick it
instead; code still enforces the team's scope, and the model never sees or computes a figure.

## Run

```
pip install -e '.[dev]'
pytest -q && ruff check src tests
uvicorn harnessdesk.api:app --app-dir src --port 8080
```
