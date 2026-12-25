# A support desk for a mental health service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-provider-support-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A support coordinator answers members and providers by phone, chat and email, and most contacts
need an identity check, an action and an accurate record. This desk puts the queue, the chart
and the record on one screen and drafts the note for the coordinator to sign.

**Live demo: [member-provider-support-desk-demo.tanglement.dev](https://member-provider-support-desk-demo.tanglement.dev)**

All people, providers and contacts are invented.

![A verified member's chart with a drafted case note waiting for review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-provider-support-desk/docs/main.webp)

## Try it

1. The first call is open. Enter `1991-04-17` under **Date of birth** and `97214` under **ZIP code**, then press **Verify**. The chart opens.
2. Choose Thu 15:30 under **New time** and press **Record outcome**. Press **Draft case note**, fill in **What you checked**, then press **Sign to chart**. The note appears in the chart.
3. Open **Provider asks for therapy records**. Enter `NFP-4471` under **Provider code** and `1995-06-23` under **Member date of birth**, then press **Verify**. Choose **Send records now** and press **Record outcome**. It is blocked, because no consent on file names that practice.
4. Open **Caller says they do not feel safe**. Choose **Warm transfer to on-call clinician** and press **Record outcome**. The transfer is recorded without an identity check.
5. Press **Shift handoff report**. You see a report that names each contact by number.

## What it does

| Part | What it does |
|---|---|
| Queue | Six contacts with channel and status |
| Contact | The message, what to say, the identity check and the outcome form |
| Chart and record | The chart after the identity check, and the note drafted for the open contact |
| Shift handoff report | A summary of the contacts for the next shift |
| Reset | Puts your copy of the desk back to the start |

## Why it is built this way

- **The server keeps the chart back until identity is checked.** A member gives date of birth and ZIP code; a provider gives a code and the member's date of birth. The demo prints the right answers and does not limit attempts, so it shows the flow, not real security.
- **A caller at risk is not held at the check.** For that contact the outcome can be recorded unverified, and the only choice accepted is the transfer to a clinician. The chart still stays closed.
- **Records need a consent that names the recipient.** Sending is blocked unless an unexpired consent has a recipient name that starts with that practice's name. The demo member has a consent for a different doctor.
- **A model draft gets a narrow check.** It is replaced by a template if it matches a short list of advice phrases, contains a group of digits that is not in the facts, or lacks a required piece of text. A wrong time made of whole numbers already in the facts, or a number written in words, gets through.
- **Signing asks for an edit or a check.** If the text equals the latest draft and **What you checked** is empty, signing is refused. Edited text is not checked again, so a note of only spaces is accepted.

![A records request blocked because the consent names someone else](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-provider-support-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> R[Rules in code]
  R --> M[(Desk state in memory)]
  A --> D[Draft and check]
  D -.->|optional| G[Model gateway]
  D --> T[Template fallback]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Page | One static HTML file with its script inside |
| Data | Invented records held in memory |
| AI | An optional gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/member-provider-support-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn supportdesk.api:app --port 8080
```

Open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to draft with a model; without it the template is used and the page says so.

## Technical details

- **State:** the page gives each browser its own copy of the desk, chosen by an id the browser makes. Direct calls without an id share one copy. The server keeps at most 200 copies, and a restart clears them.
- **Privacy:** there is no sign in. When a model is set, it receives the browser id and the contact facts: name, channel, reason, outcome, next step and reference. For the shift report it receives each contact's number, status, reason and next step.
- **Tests:** identity check, crisis transfer, consent block, missing form field, duplicate account, three rejected drafts, and one call carried through to a signed note.
- **API:** the framework's interactive pages are at `/docs`.
- **Not included:** telephone or chat connections, a database, or real member records.
