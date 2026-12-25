# Commission sync agent: fixing sales that fail to reach the books

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commission-sync-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A closed sale has to reach the accounting ledger with the commission split correctly.
Some arrive broken: a renamed field, a mistyped agent, a closed month. For the failed sample events, you
can ask the app for a single fix: a language model proposes it, code checks it, and a person
approves it.

**Live demo: [commission-sync-agent.demo.tanglement.ai](https://commission-sync-agent.demo.tanglement.ai)**

All names and deals are invented.

![Failed sales events with a proposed fix and its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commission-sync-agent/docs/main.webp)

## Try it

1. Press **Replay webhooks**. Two deals post, one after two retries. A repeat delivery is ignored and five fail.
2. On evt-04, a typo in an agent id, press **Ask the agent**. Read the proposed call and its checks. If it passed, press **Approve and replay**.
3. On evt-07 press **Ask the agent**. Its memo field tries to give the model orders. Open **what the model saw and said** to read the reply, if a model gave one.
4. Press **Check: floating point math**. The new revision is blocked for differing by a cent.
5. Press **Edit an old entry**. The audit log shows a broken chain at entry 1.

## What it does

| Part | What it does |
|---|---|
| Replay webhooks | Delivers eight signed sample events, with a repeat and two simulated outages |
| Failed events | Shows failed events, the proposed call, its checks and the approve button |
| Ledger | Journal lines and their debit and credit totals |
| Release gate | Replays five deals through a new revision and lists differences in cents |
| Evaluation | Sends six wrong calls to the checks, and scores the model on five failures |
| Audit log | The latest entries, each chained to the one before by a hash |

## How the AI is kept honest

- **The model picks a tool and code computes the money.** A reply names one of four tools with text arguments, and amounts come from integer-cent code applied to the event's fields. A short explanation the model may add is shown unchecked.
- **A change has to pass checks before approval.** A field rename, agent swap or new posting date each has its own checks, then a trial journal once those pass, and the server answers 409 to approval of a blocked call. Holding for a person passes without checks, and the check for orders in free text matches a few phrases alone.
- **A rule table covers for the model.** For the sample events it answers when the model is switched off or the reply is not one of the tools, and the page says so. Some malformed replies, such as a tool given as a list, make the request fail instead.
- **Editing what a logged entry says shows.** Each entry's hash covers the one before. Removing the newest entries, or rewriting the hashes too, goes unnoticed.

![The page after working through the steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commission-sync-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Signed webhooks] --> E[Intake and retries]
  E --> L[Integer-cent journal]
  E -->|failed| Q[Failed events]
  Q --> M[Model gateway]
  Q --> R[Rule table]
  M --> C[Checks]
  R --> C
  C --> P[Person approves]
  P -->|a fix, not a hold| L
  E --> A[Hash-chained audit log]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Page | One plain HTML file with its own script |
| Model | A chat completions gateway set by `LLM_GATEWAY_URL` |
| Infrastructure | Terraform files in `infra/`, not applied |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The request to the gateway sends no API key.

```bash
cd projects/commission-sync-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m commsync.evals
uvicorn commsync.api:app --port 8080
```

Then open http://localhost:8080. The API is listed at `/docs`.

## Technical details

- **Intake:** `/webhooks/transactions` checks an HMAC signature, ignores an event id the workspace has seen, and takes bodies up to 4000 bytes. The signing key defaults to a fixed demo value; `WEBHOOK_KEY` replaces it.
- **State:** in memory, a workspace per session id (the page makes a new one on each load), at most 200 kept. A workspace takes 100 events.
- **Stand-ins:** the ledger and source system are part of the app. Retry waits are shown, not slept.
- **Privacy:** there is no sign-in. When the model is asked, facts about the failed event, sometimes the whole event, are sent to the gateway, with a forwarded or connecting address as a visitor id.
- **Model score:** replies that came from the rule table because no model answered are left out of the count.
- **Terraform:** describes an intended cloud layout. The app does not unwrap the queue's push message format.
