# EHR Visit Sync Sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ehr-visit-sync-sandbox.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A home-care agency's visits have to reach a scheduling platform. This practice ground for
the engineer who connects the two plans the link, converts records, breaks delivery on
purpose and says what went wrong.

**Live demo: [ehr-visit-sync-sandbox.demo.tanglement.ai](https://ehr-visit-sync-sandbox.demo.tanglement.ai)**

The agencies, patients and visits are invented.

![A replay of change events with the two systems compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ehr-visit-sync-sandbox/docs/main.webp)

## Try it

1. On **1 Kickoff plan**, choose the Pinecrest agency and press **Build the kickoff plan**. You get an integration map, risks with the customer's own sentences, phases and a follow-up note.
2. Open **2 Map EHR visits**. Each record becomes one visit payload or is rejected with the reason. A converted record with a doubt carries a flag.
3. Open **3 Run the sandbox**, choose Lakeshore, keep "stale_secret" and press **Load visits and replay the EHR change feed**. Each delivery is rejected, and the agency's screen says "never updated".
4. Open **4 Diagnose + query**. The verdict names the stale secret, with event ids and a fix. Press **Events applied more than once**: no rows.
5. Back on **3 Run the sandbox**, choose "late_retry" and run it again. A cancelled visit now shows as rescheduled on the agency's screen.

## Screens

| Screen | What it does |
|---|---|
| 1 Kickoff plan | Builds the map, risks, phases and note from an agency profile |
| 2 Map EHR visits | Converts FHIR Appointment JSON and HL7 v2 SIU messages |
| 3 Run the sandbox | Sends signed change events to a healthy or faulty receiver |
| 4 Diagnose + query | Looks for known faults in a delivery log, including one you edit, and runs SQL on the run |
| 5 Eval | Scores the rules on hand-labelled logs and records |

## How the AI is kept honest

A model is optional. Tick its box to have it word the kickoff note, or the diagnosis of a serious fault on screen 4.

- **The verdict comes from rules.** The rules read the delivery log and name the fault; the model is not asked. The limit: they know a fixed list of fault types, built around this simulation.
- **A model diagnosis that cites an unknown event id made of evt_ and digits is replaced.** It also has to use a word tied to the fault. The limit: a reply that cites no event, or writes an id another way, passes if it has that word, and numbers are not checked.
- **A model kickoff note is checked for new numbers and for the integration type.** A note that fails is replaced. The limit: numbers are compared as runs of digits and commas, so some new ones pass, as do numbers written as words. The words around them are not checked.
- **A record that cannot be mapped is stopped with its reason.** A bad clinician NPI check digit or an unknown visit code gives no payload. The limit: a missing zone is assumed to be UTC-8, the same offset for every agency.
- **The query box takes one statement that starts with SELECT, on a read-only connection.** Other statements are refused, and so is a semicolon inside the query. The limit: at most 50 rows come back.

![The diagnosis of a late retry with its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ehr-visit-sync-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[plan.py]
  A --> E[ehr.py mapper]
  A --> S[sandbox.py feed and receiver]
  S --> E
  S --> Q[(SQLite in memory)]
  A --> D[diagnose.py rules]
  P -.->|optional| G[model gateway]
  D -.->|optional| G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | SQLite in memory |
| Signing | HMAC with `hashlib.sha256` |
| Page | One static HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/ehr-visit-sync-sandbox
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve   # http://127.0.0.1:8031
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions`. The app sends no key and no model name.

## Technical details

- **Clock:** time is simulated, so a given agency and fault produce the same deliveries each run.
- **Receivers:** healthy, stale secret, slow receiver (the work is done, the answer times out, the retry applies it again) and late retry (an older change arrives last). A failed delivery is tried up to four times.
- **Escalation:** two kinds of serious finding mark the case for the integrations lead.
- **Privacy:** no sign-in. Runs live in memory and the oldest are dropped after 40. With a model, details of the agency or of the fault go to that server with a client address (the first `X-Forwarded-For` entry, if sent).
- **Edited log:** the box starts with the first three deliveries of your run. A row without a signed body counts as a signature fault only when its status is 401.
- **Not included:** a real health record system, a real interface engine, patient data, and storage that outlives a restart.
