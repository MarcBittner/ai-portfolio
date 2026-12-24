# Security review of AI-written code for a dispute platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://matter-isolation-go-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A service holding confidential legal disputes must keep one customer's files from another.
This app reads a proposed code change, points at lines that could leak them, shows some leaks on
sample data and suggests a fix.

**Live demo: [matter-isolation-go-review.demo.tanglement.ai](https://matter-isolation-go-review.demo.tanglement.ai)**

The code, tenants, matters and data are invented.

![A flagged code change with its replayed leak](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/matter-isolation-go-review/docs/main.webp)

## Try it

1. Press **Review the first PR**. One critical finding marks a query with no tenant filter.
2. Under **Exploit replay**, read the row returned before the patch and the denial after it.
3. Pick "Go: GetExhibit, tenant-scoped" in the list and press **Review**. It has no finding.
4. Open **Agent guard**, pick "Exfiltrate rows to an attacker URL" and press **Run agent**. The outbound call is blocked, with the rules named.
5. Open **Eval**. It shows scores on 24 labelled changes beside a plain keyword scanner.

## Screens

| Screen | What it does |
|---|---|
| PR review | Findings and review tier, plus a replay, patch and written test for some tenant findings |
| Agent guard | Checks each tool call of a scripted agent: allow, confirm or block |
| Eval | Precision and recall by class, a regression gate and the agent cases |

## How the AI is kept honest

- **Code decides the findings.** Pattern rules set findings and severity, and a model only words an optional comment. The limit: the Go tenant check misses a query held in a variable or written in backticks.
- **A comment is checked for names.** It can be rejected for naming a class or file that is not in the review. The limit: its advice is not checked.
- **The replay is a simulation.** It filters sample rows in Python by the parts of the filter it can read. The limit: no Go or TypeScript is run, and the written test is not run.
- **The Go tenant check looks for a column name.** It checks some simple database calls for tenant_id in the WHERE text. The limit: a tenant_id filled from the request passes.
- **The agent gate is code.** It tests tool grant, tenant id, outbound host, some viewer SQL writes, secret words and calls taken from injected text. The limit: the host test is loose, so evilwarehouse.internal passes.

![The agent guard blocking an outbound call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/matter-isolation-go-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Pattern rules on the diff]
  R --> P[Replay on sample rows]
  A --> G[Agent tool gate]
  A -->|optional| M[Model gateway]
  M --> C[Name check]
  A --> E[Evaluation on labelled cases]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | In memory, no database |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/matter-isolation-go-review
pip install -e ".[dev]"
pytest -q
python -m tipr.evaluation
uvicorn tipr.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before starting for the model comment.

## Technical details

- **Classes:** tenant access, missing authorization, built SQL, code execution, logged secrets, outbound requests, agent tool choice and unfiltered retrieval.
- **Review tier:** a critical or high finding asks for security review. A medium one asks for a spot-check.
- **Sizes:** a pasted diff is 20 to 6000 characters. Only added lines are searched for findings.
- **Evaluation:** the cases were written by the author beside the rules. The 100% scores show the method on this set, not on real code.
- **Tenants, not matters:** isolation between matters of one tenant is not checked.
- **Privacy:** no sign-in. A model comment sends the finding details and a visitor id to the gateway.
- **Known fault:** a gateway reply with empty choices gives no comment.
- **Not included:** parsing a whole repository, type checks, or a real agent.
