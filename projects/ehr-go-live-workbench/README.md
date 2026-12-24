# Go-Live Workbench for a Medical Phone Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ehr-go-live-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A medical practice with an AI agent on its phones needs the agent to read its calendar
correctly. This app lets an engineer connect the appointment feed, rehearse patient calls,
fix what breaks and decide whether to go live.

**Live demo: [ehr-go-live-workbench.demo.tanglement.ai](https://ehr-go-live-workbench.demo.tanglement.ai)**

All practices, patients, payers and phone numbers are invented.

![The Connect step: the message feed beside one message traced stage by stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ehr-go-live-workbench/docs/main.webp)

## Try it

1. Keep **Practice** on Lakeshore Digestive Health and open **Connect**. The first tile reads 3/33 messages handled correctly. The selected message shows 9 AM read as UTC, which is 3 AM at the clinic.
2. Under **Send your own message**, delete FLKS0001 from the SCH line and press **Send to the interface**. The reply is ACK AE, and it names SCH-2 as empty.
3. Open **Rehearse**. Two of the six calls fail: one reads back the wrong hour, one books a colonoscopy without asking the insurer for approval.
4. Open **Debug** and press **Apply fix and replay** on both tickets. Each turns to "resolved".
5. Open **Go live** and press **Go live** to read the record. **Run the self-test** shows 8 of 8 passed.

## What it does

| Step | What happens there |
|---|---|
| Overview | Pick one of three practices and start the guided walk |
| Scope | Appointment types, payer rules and questions for the first call with the practice |
| Connect | The feed, a trace of one message, your own edits, and the interface settings |
| Rehearse | Six scripted patient calls, with the tools each one used |
| Debug | Two problem reports per practice, with the cause, a plain explanation and a fix |
| Go live | The gate checks, the go-live record and the self-test |
| Field patterns | Which problems repeat across an invented history of projects |

The other practices break in different places.

## Why it is built this way

- **The server decides whether the gate is open.** A go-live request gets status 409 while a blocking check fails, so the greyed button is not the one guard. The limit: the checks cover this feed and these calls, not every setting. Drop upper endoscopy from the approval list and the Lakeshore gate can still open.
- **Ticket status is worked out from the current settings.** The fix button changes a setting, then the checks run again. Setting Lakeshore to New York time leaves the time ticket open. The limit: the nurse line ticket only checks that the field is not blank.
- **Code decides what the agent does.** Coverage, approval rules, refill limits and nurse handoff are plain code reading the practice's settings and data. A small word matcher labels the caller's intent, and that label is only displayed. The limit: the calls are scripted, and there is no model or live caller.
- **A message leaves a trace.** A message you send shows the stages it reached, the time each took and the reply sent back. The limit: a timestamp with a year before 1000 can crash the request.

![A problem report with its trace, root cause and fix button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ehr-go-live-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[HL7 parse and check] --> N[Normalize with settings] --> F[FHIR appointment or patient check]
  W[Invented practices and feeds] --> P
  N --> C[Scripted patient calls]
  C --> G[Tickets and go-live gate]
  N --> G
  A --- S[(Settings held in memory)]
```

HL7 version 2 carries appointments between clinic systems. FHIR is the newer format.

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Interface code | Own HL7 parser and reply builder, standard library |
| Page | One HTML file with its own script |
| Storage | In memory, no database |
| Tests | pytest, plus a self-test inside the app |

## Run it

Needs Python 3.11 or newer. No keys.

```bash
cd projects/ehr-go-live-workbench
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn golive.api:app --port 8080
```

Then open port 8080.

## Technical details

- **Privacy:** the browser makes a random id, keeps it in local storage and sends it with its data requests. Settings are stored under that id. Someone who has the id can read them.
- **State:** kept for up to 500 ids, least recently used dropped first. A restart clears it.
- **Message size:** a message you send over 20,000 characters is refused with status 413.
- **Data:** three practices built from fixed seeds, each with a feed of 33 messages. The Field patterns history is written by hand. A project you take live is shown as 8 days, a fixed number and not a measurement.
- **Checks:** the appointment check covers patient, clinician, visit type, status and time order, not the full FHIR profile.
- **Self-test:** eight cases, including 300 damaged messages and the spring clock change.
- **Record:** the rollout plan in the go-live record is fixed text.
- **Not included:** a language model, a phone line, a real records system, an insurer or a network transport for HL7. Insurance checks and booking are simulated inside the app.
