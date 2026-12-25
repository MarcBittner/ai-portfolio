# Run the day for a team of sales agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://outbound-agent-ops-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone has to run a company's outbound sales agents day to day. Are they hitting their
targets, is their work good enough to send, and what should change? This desk holds weak
drafts, tries a proposed change on the same accounts before applying it and writes the weekly review.

**Live demo: [outbound-agent-ops-desk-demo.tanglement.dev](https://outbound-agent-ops-desk-demo.tanglement.dev)**

All accounts and people are invented. Nothing is sent anywhere.

![Daily targets and the reasons drafts are held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outbound-agent-ops-desk/docs/main.webp)

## Try it

The day is shared by all visitors.

1. Press **Reset the day**, then **Approve and send passing drafts**. Outreach and follow-ups move up but stay short of target.
2. Press **Drop personalisation to raise volume**. The change is rejected because more drafts would fail.
3. Press the top button in the **Change** column until no change button is left there. Each change is logged as verified. Press **Approve and send passing drafts** again: the four targets are met.
4. Under the handoff heading, type a short sentence for **Budget**, **Authority**, **Need** and **Timing** and press **Write handoff note**.
5. Press **Build the 1:1 summary**.

## What it does

| Part | What it does |
|---|---|
| Today's activity against target | Four activity counts, met or short |
| Why work is held, and the fix | Each failed check, where its fix lives and the change to try |
| Drafts | Held, waiting and sent messages with their checks |
| Qualification call to account executive handoff | Turns call notes into a result and a note |
| Change log and weekly 1:1 | Decisions taken, and a written review |

## Why it is built this way

- **A change is replayed before it applies.** The same accounts are run with and without it, and it applies only if a check holds fewer drafts or more drafts pass, with no check holding more. Limit: a change can qualify by writing fewer drafts.
- **Drafts are checked against the enriched record.** Fit, buyer role, email status, the planted rumours and the account detail are tested. Limit: a new kind of unsupported claim would pass.
- **A held draft is not approved.** An approval request naming one is refused. Limit: there is no sign-in, and the approver name is free text.
- **Permission changes are escalated.** Letting the agent send without approval is logged for a decision and left unchanged. Limit: the list of such settings is fixed in code.

![The change log with a rejected change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/outbound-agent-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app] --> D[Desk: approvals, changes, handoffs]
  D --> E[Fixed agents and quality checks] --> S[Invented accounts]
  D -->|try first| R[Replay] --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Page | One static HTML page with its own script |
| Data | Accounts generated from a seed, state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/outbound-agent-ops-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn agentops.api:app --port 8080
```

## Technical details

- **Agents:** fixed Python stand-ins, with no language model, so replays compare like with like.
- **Fit:** industry and headcount from the account record decide whether a company is a target.
- **Handoff:** an answer shorter than eight characters counts as missing. All four answered means qualified.
- **Data:** generated from one seed, so a reset returns the same day.
- **Not included:** no sending, no sign-in and no saved history.
