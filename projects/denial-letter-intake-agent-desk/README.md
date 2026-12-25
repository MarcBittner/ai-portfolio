# Denial Letter Intake Agent Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://denial-letter-intake-agent-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Payer denial letters and pharmacy faxes arrive as free text, and staff check several systems to
find what is wrong. This app reads a letter, checks four mock systems and proposes a fix that
waits for a named role.

**Live demo: [denial-letter-intake-agent-desk.demo.tanglement.ai](https://denial-letter-intake-agent-desk.demo.tanglement.ai)**

That address answered 404, "no such demo", on 25 December 2026. To try the app, run it locally. All letters, patients and systems are invented.

![An investigated denial letter with its tool trace and proposed fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/denial-letter-intake-agent-desk/docs/main.webp)

## Try it

1. Start it with the commands under Run it and open port 8080. In the inbox, press **Read and investigate** on D-01. You see the masked letter, the fields read, the calls made and the cause.
2. Press **Try approving as the wrong role** and read the refusal. Then type in **Approver name** and press **Approve as** prior-auth pharmacist.
3. Read D-05. The letter says authorization is missing, the systems show a paid claim, and no fix is proposed.
4. Read D-06, a damaged scan. No system is queried.
5. Under the checklist, tick the boxes marked blocking. The verdict moves from not ready to ready with open items.

## What it does

One screen, with these parts:

- **The problem and the systems:** a card for each of the four mock systems.
- **Work the inbox:** six built-in documents, the finding and the approval.
- **Go-live checklist:** eight items that a person ticks.
- **Executive readout:** a headline count, a table of causes and an estimate of hours saved.
- **Engagement plan:** six phases with their deliverables.
- **Audit log:** investigations and approvals, chained by hash.

## Why it is built this way

No model is used. Pattern matching reads the letter and fixed rules decide the cause.

- **A page that cannot be read is marked for a person.** It needs a patient id and a reason before systems are queried. The limit: having both fields does not show they are right, and no queue exists.
- **An approval needs the right role and a name.** The limit: the caller states the role, there is no sign-in, the name is left out of the audit log, and no system is changed.
- **Some identifiers are masked.** Patient ids, patient phone numbers and initial-and-surname patient names are masked in the letter and calls. The limit: street addresses, prescriber names and claim numbers are shown.

![A damaged scan sent to a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/denial-letter-intake-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> X[Extractor]
  X -->|readable| T[Four mock systems]
  X -->|unreadable| P[Marked for a person]
  T --> D[Diagnosis rules]
  D --> A
  A --> L[(Memory: sessions and audit)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Store | None, state is lost on restart |
| Page | One static HTML file |
| Tests | pytest, httpx |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/denial-letter-intake-agent-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn dlintake.api:app --port 8080
```

One test fails today.

## Technical details

- **Failing test:** it reads the raw result of the agent, which still holds the patient id. The API removes that field before sending.
- **Checklist:** five items are blocking. The app's text calls them the first five, but the fifth blocking item is seventh in the list.
- **Hours estimate:** it uses fixed planning minutes for each cause and your monthly volume. It is not a measurement.
- **Audit:** refusals are not logged. Each row keeps a shortened SHA-256 hash of its content and the row before.
- **Sessions:** a page reload starts a new one. They are held in memory, and past 200 the oldest is dropped.
