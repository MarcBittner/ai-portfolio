# AI lifecycle governance desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A health plan runs several AI systems and needs to know who owns each one, what it may read and how
to stop it. This app puts them in one registry and logs access decisions made by written rules.

This demo is not hosted; run it on your own machine. All plans, members, people and numbers are invented.

![A care briefing with the reads that were withheld](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-lifecycle-governance-desk/docs/main.webp)

## Try it

1. Press **Write the brief**. The briefing lists the facts it used with their sources, and the reads it was denied with the rule.
2. Press **Hostile sample**, then **Send to the provider support assistant**. The request is blocked and does not reach the model.
3. Press **Run the eval gate**: it fails because the draft asks for member records. Press **Remove the member_phi scope** and run it again. It passes and the system goes live.
4. Press **Update the prior authorization playbook**, then **Normal sample** and send it: the page shows playbook version 2.
5. Press **Contain the provider support assistant**. Its next request is refused.

## What it does

| Part | What it does |
|---|---|
| Care briefing | Facts for one employer plan, a benchmark and a suggested opening question |
| Provider support | Screens a request, then answers from the playbook |
| Eval gate | Access cases that the draft briefing must pass to go live |
| Change policy once | One edit to the playbook, and a kill switch |
| Registry and audit | Owners, scopes and status, and a log of decisions |
| MCP call | A tool call that goes through the same access rules |

## How the AI is kept honest

- **Access decisions come from code.** A pure function weighs the kill switch, data scopes, employer plan and member records. The limit: the briefing and support answer read some text directly, so a scope removed through the API does not stop them.
- **The injection screen is one layer.** A few text patterns hold a request before the model sees it. The limit: other wording gets through.
- **Model text gets a simple check.** Some replies, such as ones with an email address, are replaced. The limit: a wrong sentence can pass.
- **The gate tests access, not answers.** The briefing goes live when its access cases all pass and it is not contained. The limit: only this system has cases, and a draft can still be run as a preview.

![The eval gate and the registry after the steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-lifecycle-governance-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Platform: registry, context, audit]
  P --> G[Guard rules]
  A --> M[MCP-style endpoint] --> P
  P -.-> L[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Data | Invented data in code; one copy per session id sent by the page, in memory |
| Model | Optional chat completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a labelled guard suite |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
pip install -e ".[dev]"
pytest -q
python -m lifecycle_desk.evalrun
uvicorn lifecycle_desk.api:app --port 8080
```

## Technical details

- **Audit log:** each entry's hash covers the entry before it. The app does not verify the chain, and only the latest 200 entries are kept.
- **Registry:** the eval scores of the other systems are sample values, not results.
- **Sessions:** at most 100 are kept, and they are lost on restart.
- **MCP:** `POST /mcp` answers `tools/list` and `tools/call` only. It is not a full MCP server.
- **Model:** the request carries no key and no model name. Without a gateway the question is fixed, the support answer quotes the playbook, and both are labelled.
- **Not included:** sign-in, a saved store, alert delivery and drift metrics.
