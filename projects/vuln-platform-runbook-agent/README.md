# Vulnerability Platform Runbook Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vuln-platform-runbook-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When an alert wakes the engineer on call, the first job is to find what changed. This app reads the
evidence for an incident, points at a likely cause and change, and prepares steps that a person has
to approve.

**Live demo: [vuln-platform-runbook-agent.demo.tanglement.ai](https://vuln-platform-runbook-agent.demo.tanglement.ai)**

All incidents, logs and secrets are invented. No command is run.

![An analyzed incident with the blamed change and proposed steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vuln-platform-runbook-agent/docs/main.webp)

## Try it

1. Press the first incident, pods restarting after a memory-limit change. The alert card says PAGE, and the page counts the secret and personal values it removed.
2. Press **Analyze (deterministic)**. One change is blamed, and three steps are proposed.
3. Press **Approve (dry run)** on a step. The **Audit trail** records it.
4. Choose the incident about a brief latency blip and analyze it. No cause is named and no change is blamed.

## What it does

The app has one screen.

- **Incident picker:** four guided incidents and a list of all twelve.
- **Alert and evidence:** error budget burn, the paging rule and the redacted evidence.
- **Analysis:** cause, a table of candidate changes, proposed steps, a timeline and a postmortem or review note.
- **Audit trail:** recent approval requests and their results.
- **Eval:** the rules scored on the twelve incidents.

## How the AI is kept honest

- **Rules find the cause.** Signal patterns pick it, and a tie or no signal gives no answer. The optional model only writes the explanation and may suggest a command.
- **A change is blamed by three tests.** It must be in the 60 minutes up to the alert, in the same cluster and of a matching kind. Certificate expiry blames no change.
- **The command gate is a short list.** A command must match an allowed form and avoid a list of blocked words and symbols. It is a pattern check, so some risky forms pass, such as a terraform apply with its destroy flag.
- **Some secret shapes are removed.** JWT tokens, AWS key ids, emails and values after `token=` or `password=`, up to the first space, are masked.

![The eval table for the twelve invented incidents](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vuln-platform-runbook-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Redaction] --> Z[Cause, change and burn rules]
  A -.on request.-> G[Shared model gateway]
  G --> V[Citation and command check] --> A
  A --> H[Command gate and audit]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | An optional chat-completions gateway |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/vuln-platform-runbook-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh eval    # exits 1 if the scores fall below the stored baseline
./run.sh serve   # http://localhost:8040
```

Set `LLM_GATEWAY_URL` to enable **Ask the model to narrate**.

## Technical details

- **Paging rule:** page when burn is at least 14.4 over 1 hour and 5 minutes, or 6 over 6 hours and 30 minutes. Burn is rounded to one decimal first.
- **Model answers:** the check reads citations written like [e4] and rejects an answer with none, or with an unknown one. Wording is not fact-checked.
- **Approval:** a `terraform apply` runbook step also asks for a second approver name. There is no sign-in, so the name is not verified.
- **Data:** twelve incidents of six types, one with no clear cause, built from templates. A full score there shows the rules are consistent, not that they work on a real cluster.
- **Privacy:** there is no database, and the audit list is kept in memory.
- **Not included:** no live cluster, metrics or infrastructure state is read.
