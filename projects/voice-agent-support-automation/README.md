# Voice API Support Automation

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://voice-agent-support-automation.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support team for a speech-to-text service answers the same setup mistakes again and again. This
app finds the cause of a ticket, tests a fix, drafts the reply, and marks what still needs a person.

**Live demo: [voice-agent-support-automation.demo.tanglement.ai](https://voice-agent-support-automation.demo.tanglement.ai)**

All accounts, tickets and logs are invented. No message is sent anywhere.

![A ticket with its cause, fix and routing decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-agent-support-automation/docs/main.webp)

## Try it

1. The first ticket, T-101, is already open. Its transcripts come back empty. The fix found is sample_rate=8000, and the ticket is marked as handled automatically.
2. Press **Draft reply**. A shared model words the reply. With no gateway set, a template is shown instead.
3. Open ticket T-107. The text and logs point to the wrong language, but the replay finds the wrong sample rate, so a person decides.
4. Open **Recurring work** to see causes that repeat across accounts, then **Eval** to see the classifier scored against hand labels.
5. Open **Try your own**, change the settings and press **Replay and fix**.

## Screens

| Screen | What it does |
|---|---|
| Ticket queue | Tickets, the cause, the steps and who does each, and the reply draft |
| Recurring work | Causes both readings agree on, seen three or more times across at least two accounts, with a snippet |
| Eval | Per-class scores for the classifier and a text-only keyword router, and the pass gate |
| Try your own | Request settings run against a recorded sample description |

## How the AI is kept honest

- **The model only words the reply.** Code picks the cause and the fix. A model draft containing a banned string such as refund is rejected. The draft is not fact-checked.
- **Two readings must agree.** A ticket is marked automatic only if the cause read from text and logs matches the cause found by the replay, the fix passes, the cause is on the safe list, and the account's usage has not fallen 30% or more.
- **The replay is a set of rules, not a speech engine.** Each sample is a short record of encoding, rate, language and longest pause. There is no audio. A pass means the rules are satisfied.
- **The score is small.** The classifier matches 30 of 31 hand-labelled tickets against 26 for the keyword router. Rules and tickets were written for this project, so this is not a measure on real traffic.

![The evaluation gate and per-class scores](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/voice-agent-support-automation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Ticket] --> C[Classifier rules]
  T --> R[Replay rules]
  C --> P[Routing policy]
  R --> P
  R --> D[Template or model draft]
  D -.on request.-> G[Shared model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Page | One static HTML file with a plain script |
| Model | An optional chat-completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/voice-agent-support-automation
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn voice_support.api:app --port 8080
```

Set `LLM_GATEWAY_URL` before starting to get model drafts.

## Technical details

- **Data:** 31 tickets from 12 accounts. The queue marks 17 as automatic and 14 for a person.
- **Person causes:** a strongest reading of key scopes, a limit increase, billing, security, an incident, a feature request or unclear sends a ticket to a person. A ticket that mentions one of these but reads more strongly as a safe cause can be marked automatic.
- **Minutes saved:** the screen's figures rest on assumed minutes per cause and an assumed share for person tickets, listed in `data.py`.
- **Privacy:** there is no sign-in and no database. A model draft sends the cause, the fix and the replay result to the gateway, with the request's forwarded or network address for rate limits.
- **Not included:** no help desk, mail or real speech service is connected. The line about weekly audit sampling on the page describes a process that is not built.
