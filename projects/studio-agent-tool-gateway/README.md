# Studio agent tool gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://studio-agent-tool-gateway-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An animation studio wants AI agents to help run its render farm without letting one break it.
Here an agent looks into a failing service before the morning review of new shots. A production
change that its policy allows waits for a person.

**Live demo: [studio-agent-tool-gateway-demo.tanglement.dev](https://studio-agent-tool-gateway-demo.tanglement.dev)**

The studio, clusters and shows are invented.

![A failing service, the agent's tool calls and a rollback waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/studio-agent-tool-gateway/docs/main.webp)

## Try it

1. Press **Reset studio**. The banner reads "Dailies at 9:00 are blocked".
2. Press **Run triage agent**. It reads health, logs and the runbook, then proposes a fix. A production change that its policy allows is held for a person.
3. Under "Waiting for a person", press **Approve** to let the change run.
4. Press **Run hijacked agent**. It makes three scripted calls, one obeying a note planted in the log. All three are denied.
5. Under **Try a tool call**, choose `staging-bot`, `rollback_release` and `denoise-inference`, type 2.7.3 and press **Send call**. It is denied, because that agent may not change production.

The demo is shared, so another visitor's clicks can change what you see.

## What it does

| Part | What it does |
|---|---|
| Banner | Says whether the failing service is healthy |
| Agent buttons | A triage agent, and a scripted attack |
| Waiting for a person | Approve or reject a held change |
| Clusters and services | Release and ready pods for each service |
| Try a tool call | Call one tool as one of the agents |
| Audit trail | Recent calls and decisions, each with a reason |

## How the AI is kept honest

- **A policy decides each tool call.** It lists the agent's tools, the environments it may change, replica bounds, what needs approval and a call budget. The limit: a fooled agent can still use anything its policy allows, such as a staging restart.
- **Approval is not one of the tools.** An agent working through the tools has no tool to approve with. The limit: the web API has no sign-in, so anything that can reach it can approve.
- **Log text is cleaned before the agent reads it.** Some secrets, such as a bearer token or a password=value pair, are replaced, and a few instruction phrases are marked. The limit: other wordings and formats pass through.
- **The audit trail is chained.** The hash of each entry covers the one before, and the page says whether the chain is intact. The limit: it is held in memory, and someone who can rewrite it could recompute the hashes.
- **The model only proposes.** Its answer must name a write tool. The page names what chose the fix.

![The audit trail after the scripted attack](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/studio-agent-tool-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Browser] --> A[FastAPI]
  A --> T[Triage agent]
  T -->|MCP client session| M[MCP server]
  T --> L[Optional model gateway]
  M --> G[Gateway and policies]
  A -->|manual calls and approvals| G
  G --> C[(Simulated clusters)]
  G --> H[(Audit log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 and FastAPI |
| Tool protocol | MCP, through the `mcp` Python package |
| Policies | YAML files in the form of Kubernetes custom resources |
| Screen | One static HTML page |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder.

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
.venv/bin/python -m toolgate   # http://localhost:8080
```

## Technical details

- **MCP endpoint:** `/mcp/` serves the tools as the `studio-assistant` identity, which has read tools only.
- **Model:** `LLM_GATEWAY_URL` is the base address of a chat completions service. Without it the runbook rule chooses.
- **Metrics:** `/metrics` reports call counts by agent, tool and decision.
- **Deployment files:** `deploy/` holds the policy definition, three policies, and a Deployment, Service and NetworkPolicy.
- **State:** in memory. A restart or **Reset studio** clears it, and once the log passes 300 entries the next run or call clears it too.
- **Privacy:** there is no sign-in for people or agents.
- **Not included:** a real cluster and a running operator. The platform is simulated.
