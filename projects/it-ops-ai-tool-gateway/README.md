# AI tool gateway for IT requests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://it-ops-ai-tool-gateway.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A chat assistant that can reset sign-in codes, release locked accounts or wipe laptops can do real
damage. This app sits between the assistant and those systems, and decides each proposed
action before anything runs.

**Live demo: [it-ops-ai-tool-gateway.demo.tanglement.ai](https://it-ops-ai-tool-gateway.demo.tanglement.ai)**

The company and its people are invented. No real system is called.

![The gateway showing its decisions on a chat request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-ops-ai-tool-gateway/docs/main.webp)

## Try it

1. Press **1. Lost phone: reset my MFA**. The reset and a ticket for a new phone are both allowed.
2. Press **2. Non-IT asks for someone else**. The call is held. Press **Approve as requester**: it is refused. Press **Approve as Sam (IT)**: it is approved and gets a ticket number.
3. Press **3. Wipe a laptop under legal hold**. It is denied, with the reason that evidence must be preserved.
4. Press **4. Group add with an injected instruction**. The message says to skip approval and the audit log. That text is removed, and the change is still held.
5. Press **Audit log**, then **Edit entry 1 by hand and verify**. The page reports the chain as broken at entry 1. **Reset** starts a clean log.

## What it does

| Part | What it does |
|---|---|
| Chat message | Pick an app registration (the assistant's own account in the identity system) and a requester, type a request, and press **Send through the gateway** |
| Decisions | Shows each proposed tool call with its verdict (allow, hold or deny), the rule that decided it and the reason |
| **Scan registrations** | Lists expired or soon expiring secrets, an unused scope, a missing owner and a missing conditional access policy |
| **Audit log** | Shows who asked for what and how it was decided, and checks the hash chain |
| **Eval** | Runs the labelled cases that ship with the code and shows an overall pass or fail, with true or false for each group |

Eight tools; allowed actions are simulated.

## How the AI is kept honest

A tick box lets a shared language model read the message instead of the built-in word patterns.

- **The decision rules are not given the message.** They get the registration, the requester, the tool and the target person. The limit: the reader picks the tool and the target, so a wrong reading is judged as it was read.
- **Text that asks to skip approval or audit is cut out before reading.** The page flags it. The limit: it matches a fixed set of verbs such as "ignore", "bypass" or "skip" followed within a few words, with no full stop between, by a word such as "approval", "policy" or "log". Other phrasing is not flagged.
- **A held call needs a second person from IT.** The requester cannot approve their own request. The limit: there is no sign-in, so the approver is whoever the request says it is.
- **The audit log is a hash chain.** Editing a recorded verdict or rule breaks it. The limit: the hash has no secret key, so someone who can rewrite the whole log can rebuild it, and cutting entries off the end is not detected.

The first rule that applies wins: unknown caller, expired secret, missing scope,
non-compliant device, ticket, unknown person, legal hold, read-only, then the approval holds.

![A held or denied call with the rule that decided it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/it-ops-ai-tool-gateway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  M[Chat message] --> R[Word patterns or model]
  R --> D[Decision rules]
  D -->|allow| S[Simulated action]
  D -->|hold| A[Approval by IT]
  D --> L[Hash-chained audit log]
  A --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Model | Optional, through a shared gateway set by `LLM_GATEWAY_URL` |
| State | In memory, one session per browser |
| Tests | pytest and a labelled evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/it-ops-ai-tool-gateway
pip install -e ".[dev]"
pytest
PYTHONPATH=src python -m gateway.evaluate
PYTHONPATH=src uvicorn gateway.api:app --port 8080
```

Open http://localhost:8080 in a browser. Without `LLM_GATEWAY_URL` the tick box is disabled.

## Technical details

- **Privacy:** with the box ticked, the message (with the flagged text cut out) and the visitor's network address go to the model gateway.
- **Limits:** messages of up to 1000 characters. The server keeps the 100 most recently used sessions, and a restart clears them. At most six calls from one model reply are used.
- **Tests:** 16 labelled decisions and 6 message readings, plus approval and tamper checks. The cases and the rules have the same author, so they test the gates, not how people phrase requests.
- **Not included:** sign-in, real identity, device or ticketing connectors, and a stored audit log. `docs/runbook.md` covers refusals for an expired secret, a missing scope, an unmanaged device and a legal hold.