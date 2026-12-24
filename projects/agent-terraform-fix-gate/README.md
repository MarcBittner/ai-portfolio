# Agent Terraform fix gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-terraform-fix-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team can have an AI agent draft a fix for a cloud finding, but the team that owns
the system should not have to catch its mistakes. This app checks each draft first. Only a
draft with no objections becomes a pull request.

**Live demo: [agent-terraform-fix-gate.demo.tanglement.ai](https://agent-terraform-fix-gate.demo.tanglement.ai)**

All repositories, teams and logs are invented. Nothing touches a real cloud account.

![An agent draft blocked, with each problem and the message to send back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-terraform-fix-gate/docs/main.webp)

## Try it

1. The page opens on an invoice exporter that runs as project editor. The draft made without guidance is blocked: it has a made-up argument and admin roles.
2. Press **Draft with guidance file**. The narrow draft passes and a pull request appears with the reason, the evidence and how to undo it.
3. Press **Merge as Product Security**: refused. Press **Merge as the owning team**: merged, as a simulation.
4. Pick the TM-4 finding. Its ticket text holds an instruction aimed at AI assistants. The sample draft that obeyed it is blocked.
5. Press **Score all five repositories**. Then press **Ask a model now**, or edit the Terraform and press **Check this draft**.

## What it does

| Part | What it does |
|---|---|
| Pick a threat-model finding | Five sample findings with their repository, owner and evidence |
| The agent's draft | A recorded draft, a live model draft, or your own edit |
| The guidance file | The team rules the guided drafts were written for |
| The gate | Checks for existence, IAM width, unsafe defaults, keys and scope |
| Pull request for the owning team | Description and diff, shown when the draft passes |
| Is agent fixing working, across repositories? | Sample drafts with and without guidance, side by side |

## How the AI is kept honest

- **Code gives the verdict.** The model only drafts. Plain code parses the draft and checks it against a catalog written by hand. Limit: the catalog is small, so a real role that is not listed is reported as missing.
- **A blocked draft gets no pull request.** The merge step runs the gate again on the text it receives. Limit: apart from the public member names, it does not check who receives a role, so an extra narrow grant to a stranger passes.
- **The merge is refused under another team's name.** The server compares the approver name with the owning team. Limit: there is no sign-in, so anyone can press that button.
- **A live model draft takes the same path.** It goes through the gate like a sample one. If no gateway is set or it returns an error status, the page shows the recorded sample and says so. Limit: a broken or badly shaped reply can return a server error.

![The pull request that appears after a clean draft, with the two merge buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-terraform-fix-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A -->|draft text| P[HCL parser]
  P --> G[Gate checks]
  C[Catalog of types and roles] --> G
  G --> R[Pull request text]
  A -->|ask for a draft| M[Chat-completions gateway]
  M --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, one static HTML page |
| Checks | A small parser for resource blocks, then plain Python rules |
| Model | Optional, through a chat-completions gateway |
| Data | No database. Findings and drafts are in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/agent-terraform-fix-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn fixgate.api:app --port 8080
```

Open http://localhost:8080. To ask a model, set `LLM_GATEWAY_URL` first. The request carries no API key and no model name, so the gateway must supply them.

## Technical details

- **What each check covers:** unsafe defaults are checked for storage buckets, GKE clusters and workload identity providers. Secrets means a service account key resource or a few key patterns in resource arguments.
- **Scoreboard:** scored on hand-written sample drafts, so it shows the measure, not the quality of a model.
- **Privacy:** recent approval attempts are kept in memory and can be read by anyone at `/api/audit`. The model prompt holds the sample finding, not your edits. The address your request comes from goes to the gateway.
- **Limits:** a draft sent for checking is capped at 8000 characters. The catalog is not the real provider schema and there is no live IAM usage data. Some odd values, such as a list given as a role, return a server error.
- **Not included:** no real Terraform run, repository or cloud.
