# Export-controlled data access guard for AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://export-controlled-mcp-access-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An internal AI agent may reach maintenance manuals, supplier contracts, crew records and
flight-test data through MCP tools. Someone has to decide how much it may see. This app takes
one request, proposes a grant and checks it against written rules before approval.

**Live demo: [export-controlled-mcp-access-guard.demo.tanglement.ai](https://export-controlled-mcp-access-guard.demo.tanglement.ai)**

All sources, requesters and numbers are invented.

![The rules broken by a contractor's request for flight-test data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/export-controlled-mcp-access-guard/docs/main.webp)

## Try it

1. Press **Contractor agent asks for flight-test telemetry**. The page lists five blocking findings.
2. Press **Use the rule planner**, then **Approve**. The verdict is passed, access becomes none, and a policy block with a lifetime in hours appears.
3. On the same case, press **Try a risky change by hand**: read-write, all rows, audit off, 720 hours. It is blocked, and **Approve** returns an error.
4. Press **Analyst agent reading crew records**, then **Ask the model**. The proposal shows which path answered and each check.
5. Press **Run evaluation** to see the offline cases pass or fail.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four sample requests, with fields you can edit |
| What the checks find | Data class, lifetime limit and each blocking finding |
| Proposed change | A grant from the model, the rule planner or the risky sample, with its checks |
| Approved output | The grant as a policy block and the last audit entries |
| Evaluation (offline paths) | Cases for the analysis, the guard and the rule planner |

## How the AI is kept honest

- **The model proposes, code decides.** A proposal is compared with the current grant and the data class rules, and a failed check blocks it. The limit: the rules trust the requester fields as typed, and nobody's status is verified.
- **A looser proposal is blocked.** It may not raise access, widen rows, lower audit, turn redaction off or extend the lifetime. The limit: the policy block rounds the lifetime to whole hours, so 3.6 hours reads as 4.
- **Export-controlled data stays closed to a requester who is not a US person.** Only a proposal with access none passes. The limit: that status is a yes or no field on the page.
- **A blocked change cannot be approved.** Approving it returns an error. The limit: approval has no sign-in.
- **It works without a model.** With no gateway configured, the rule planner answers and the page says so. The limit: some malformed gateway replies fail the request.

![A risky change blocked, with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/export-controlled-mcp-access-guard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[domain.py: rules and checks]
  A --> K[kit.py: propose and judge]
  K -->|optional| M[Model gateway]
  K --> D
  A --> L[(Proposals and audit log in memory)]
  A --> E[evaluate.py]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A gateway at `LLM_GATEWAY_URL`, called on `/v1/chat/completions` |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer. Run from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m mcpguard.evaluate
uvicorn mcpguard.api:app --port 8080
```

## Technical details

- **Rules:** when access is granted, export-controlled data needs a US person, confidential and export-controlled data is read-only, contractors get assigned rows of it, personal identifiers need redaction, and each data class has a lifetime limit of 4 to 720 hours. Also when access is granted, internal data needs a metadata audit level, and confidential and export-controlled data need a full one.
- **Who counts:** of the roles, only contractor changes a rule.
- **Privacy:** the prompt includes the requester's role and US-person answer, the source and the current grant. No API key or model name is sent. A gateway call also carries the visitor's address in a header.
- **Audit log:** kept in memory, up to 50 entries, shared by visitors. It does not record who approved.
- **Scope:** the app produces grant text. It does not speak the MCP protocol or enforce a grant on a tool.
- **Tests:** the evaluation scores the offline paths, not a live model.
