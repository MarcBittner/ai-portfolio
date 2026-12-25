# Sorting a Morning of Property Submissions

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://underwriting-queue-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An underwriter starts the day with a stack of commercial property submissions. Code sorts them
into quote, need info, refer or decline, and shows the guideline behind each finding. A model
may word the note. A release gate replays the queue
against a proposed change to the agent.

**Live demo: [underwriting-queue-triage.demo.tanglement.ai](https://underwriting-queue-triage.demo.tanglement.ai)**

All accounts, guidelines and labels are invented.

![The underwriting queue and the checks for one account](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/underwriting-queue-triage/docs/main.webp)

## Try it

1. Open the page. **Northgate Cold Storage** is selected and marked refer, because writing it would take its county past the limit of $60M.
2. Press **Write the underwriter note**. A note appears with a "Written by:" line. If code threw out a model draft, the page says why.
3. Click **Pinecrest Lodge** in the queue and press **quote**. The page answers "not recorded" and asks for a reason.
4. Type "brush cleared, inspection attached" as the reason, then press **quote** again. The page answers "recorded".
5. Under **3. Ship a change to the agent?**, press **request-loss-runs**, which passes. Then press **trust-broker-note** and **skip-accumulation**. Each is blocked, with the account named.

## What it does

| Part of the page | What it does |
|---|---|
| **1. This morning's queue** | Ten accounts, quotable ones first, then by premium within each call |
| **2. Why the agent said that** | The checks, the note button and your call |
| **3. Ship a change to the agent?** | Three proposed changes and their results |

## How the AI is kept honest

- **Code makes the call.** Six checks apply seven guidelines, and the strictest finding wins. The model's text does not change the call. Limit: the checks are simple rules over invented fields.
- **A model note is checked before it is shown.** It is thrown out if it names a rule in the form "G-04" that no check raised, or lacks the letters of the call. Limit: "preferred" counts as stating "refer".
- **More checks apply when there is a finding.** The note must cite a raised rule. The words "approve", "approved", "bound" and "bind" are rejected unless the call is quote. Limit: "approval" and "_approved_" pass, and a note can cite correctly and still argue the wrong way.
- **A looser call needs a reason.** The server does not record one with fewer than 15 characters. Limit: the reason is not judged, and there is no sign-in.
- **A wrong call blocks a change.** The gate compares each account with a label written from the guidelines. Limit: ten accounts show the method, not the accuracy.

![A change to the agent blocked by the release gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/underwriting-queue-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Guideline checks]
  A -->|on request| N[Note writer]
  N -->|optional| M[Model gateway]
  M --> C[Note checks]
  C --> B
  A --> G[Release gate]
  G --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Data | Accounts, guidelines and labels in `data.py` |
| AI | An optional chat completions endpoint for the note |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/underwriting-queue-triage
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn uw_triage.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to have a model word the note.

## Technical details

- **Broker note:** the current agent does not use it to decide. It is sent to the model as untrusted text. The proposed change **trust-broker-note** does use it.
- **Without a model:** with no gateway, or an error status from it, a built-in note is shown and the page says so. Some broken replies and connections make the request fail.
- **Waiting:** a busy gateway is tried up to three times, so a note can take minutes.
- **Privacy:** the account name, type, call, insured value, premium, findings and broker note go to the gateway with your address as the request reports it. No key or model name is sent.
- **Storage:** your call is answered with a message and not saved.
- **Dates:** ages are counted from 2026.
- **Not included:** real submissions, pricing, sign-in, a database.
