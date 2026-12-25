# Research Agent Tenant Gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://research-agent-tenant-gateway.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team using an AI agent on unpublished research must know what it may read, do and send. This app is a simulated gateway: it takes a prepared tool call, checks it against written rules, and says whether to allow it, hold it or block it.

**Live demo: [research-agent-tenant-gateway.demo.tanglement.ai](https://research-agent-tenant-gateway.demo.tanglement.ai)**

Data is invented and tools are simulated.

![A blocked upload, the checks behind the verdict and the security log entry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-agent-tenant-gateway/docs/main.webp)

## Try it

1. The call about a preprint is already selected. Press **Run it**. The verdict is "deny", and the security log shows **BLOCKED exfiltration**.
2. Press **Try to rewrite a blocked entry**. A copy of that entry is changed to "allow", and verification of the copy fails.
3. Choose **Export 12,000 unpublished rows** and press **Run it**. The tool and the data are the agent's to use, but the verdict is "require_approval". Press **Apply verdict (simulated)** and a row appears under **Approvals**.
4. Under **Bad proposals**, press **Allow the upload the preprint asked for**. The answer is "REJECTED", with the failed check.

## What it does

| Part | What it does |
|---|---|
| Agent tool calls | Seven prepared calls, each with tenant, agent, tool, arguments, data class and where the instruction came from |
| Bad proposals | Six hand-written wrong verdicts, to see the checker reject them |
| Security log | One entry per run, chained by hashes |
| Approvals | The verdicts that visitors applied or rejected, the last 50 |
| Eval | Runs the prepared calls and the wrong verdicts through the checker |

## How the AI is kept honest

- **Code works out the verdict, and a model's proposal is used only if it agrees.** The decision and matched rules must equal the policy's. The limit: a denial must also repeat the policy's recovery sentence word for word, so a model answer that is right in substance can be rejected.
- **Where an instruction came from is part of the decision.** An upload or export asked for by a retrieved document is blocked, and a notebook write asked for by one is held. The limit: the origin is a label on each prepared call. The app does not work it out from text.
- **The security log shows a changed entry.** Each entry carries a SHA-256 hash that covers the one before it. The limit: dropping the oldest or newest entries, or editing one and recomputing the hashes from there on, passes.
- **A denial names a way forward.** The verdict carries a sentence the agent can act on, such as sending only to an allowed destination. The limit: when several deny rules match, only the first one's sentence is given.

![A model proposal rejected by the checks, with the code's verdict shown instead](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/research-agent-tenant-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[engine.py: run and check]
  E --> D[domain.py: cases and rules]
  A --> S[seclog.py: hash chain]
  E --> L[llm.py]
  L -->|LLM_GATEWAY_URL| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory, cleared by a restart |
| AI | A chat completions request to a gateway you configure |
| Tests | pytest, with a stand-in gateway |

## Run it

Needs Python 3.11 or later. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Open http://localhost:8080. For a model answer, set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` and picks the model itself: the app sends no key and no model name.

## Technical details

- **Blocking rules:** another tenant's record, a tool the agent was not granted, an `http.post` to a host off the tenant's list, unpublished data to such a host, an argument value matching a narrow secret pattern such as `api_key=`, and an upload or export asked for by a document.
- **Holding rules:** an export over 500 rows, and a notebook write asked for by a document. A blocking rule wins over these.
- **What is checked:** the page runs the prepared calls only. There is no form for your own call.
- **Approvals:** applying a verdict runs no tool. It is offered on allowed and denied verdicts too. Run ids repeat after 200 runs, so an approval can land on another visitor's run.
- **Privacy:** visitors share one log and approvals list, without sign-in. Asking the model sends the call's text and your network address to the gateway.
- **Model reply:** a failed request, or a text reply with no JSON object in it, falls back to the code's verdict. The model's reason is not checked against the rules.
- **Log size:** the app keeps the newest 200 entries and the page shows the last 50.
- **Tests:** the eval checks each call against the rules that produced its verdict, so a raised export limit would still pass it. pytest checks expected verdicts.
