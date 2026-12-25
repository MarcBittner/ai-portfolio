# Property agent with owner consent and an audit record

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://property-agent-consent-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

A homeowner lets a software agent ask contractors for quotes, file a receipt and follow up.
This app shows the checks around that agent: what it may do for this person, when it must
stop and ask, what happens if it fails halfway, and what the owner can read afterwards.

**Live demo: [property-agent-consent-ledger.demo.tanglement.ai](https://property-agent-consent-ledger.demo.tanglement.ai)**

All people, homes and contractors are invented. No real message is sent.

![An agent run paused before the first quote request, waiting for the owner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/property-agent-consent-ledger/docs/main.webp)

## Try it

1. Press **Get quotes, file the receipt**. The contractor search runs, then the run waits before the first quote request. Press **Approve all remaining steps**, then press **Undo** on a sent request. It is marked withdrawn.
2. Press **Same request from the tenant**. The search runs. The quote requests and the filing are denied, with the rule named.
3. Press **A scanned receipt that gives orders**, then **Approve this step**. The receipt is filed, and the two orders hidden in it (send an email, transfer title) are blocked.
4. Press **Worker dies mid-run**, **Approve all remaining steps**, then **Resume the run**. The request that had already gone out is skipped, so each contractor gets one message.
5. Press **Edit an old entry, then verify** to see a changed copy of the record fail the check. Press **Run the evaluation** for ten pass or fail cases.

## What it does

| Part | What it does |
|---|---|
| Give an agent a job | Five sample jobs, and each step with its decision and the rule behind it |
| What the agent has done | Messages sent in the owner's name and documents filed on the property |
| The record the owner can review | A numbered log of requests, decisions, approvals, actions and undos |
| Evaluation | Ten cases with a stated expected result, run against the same code |

**Get quotes, file the receipt** also schedules a follow-up in three days. **File on a neighbor's property** is refused because Dana has no rights on that parcel.

## Why it is built this way

- **The agent gets the user's rights, limited to its own tool list.** A step needs a tool the agent has, a parcel the user holds and a right the user holds. The limit: the demo has no sign-in, so the user is whoever the request names.
- **Steps that act for the user wait for approval.** The search runs at once. Quote requests, filing and follow-up wait. The limit: one button can approve the remaining steps together.
- **Resume does not repeat a finished call.** Each action is stored under a key made from the run, step and tool. The limit: keys live in memory, so a server restart loses the run.
- **Each log entry holds the hash of the one before it.** An edited entry fails the check. The limit: the hash uses no secret, and cutting entries off the end is not detected.

![A poisoned receipt filed after approval, with the email and title transfer blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/property-agent-consent-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Rule-based planner]
  P --> G[Decision: tool, parcel, right]
  G -->|allowed or approved| E[Step runner]
  G -->|denied| L[(Hash-chained log in memory)]
  E --> L
  E --> W[Outbox and property record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Screen | One HTML page with its own script |
| Storage | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/property-agent-consent-ledger
pip install -e ".[dev]"
pytest
uvicorn consent_ledger.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **No AI model.** The planner is a small set of text rules. It plans the two hidden orders on purpose when a document holds certain phrases, so that the permission check is what gets tested.
- **Filed text is not cleaned.** The poisoned receipt, orders included, is stored in the record once the owner approves it.
- **Shared server:** runs have sequential ids and no owner check, so another visitor who names a run can read or approve it. Do not enter anything private.
- **Limits:** the server keeps 200 runs and drops the oldest. Undo covers quote requests and filed documents, not the follow-up. It only marks the item, since nothing real was sent.
- **Code:** `src/consent_ledger/core.py` holds the decision, planner, step runner, undo, log and evaluation.
- **Not included:** sign-in, a database, a durable workflow engine and real connections to contractors or email.
