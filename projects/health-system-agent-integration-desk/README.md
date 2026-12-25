# Why did this specialty drug refill miss its ship date?

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Staff at a health system open four systems to find out why a refill is stuck. This app
reads the four records, names the cause, proposes a fix, and asks a named role to approve
it before logging it. It also carries a go-live checklist and a short readout.

This project has no live demo; run it on your own machine with the commands below. The
patients, prescribers and records are invented.

![The refill queue with one stuck refill diagnosed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-system-agent-integration-desk/docs/main.webp)

## Try it

1. In the refill queue, press **Investigate** on the first patient. You see the four calls, with the patient number masked, and the cause: authorization expired.
2. Press **Investigate** on the third patient. The cause is an address mismatch, and the two addresses are shown.
3. Type a name in **Approver name** and press **Try approving as the wrong role**. It is refused. Then press the approve button for the care coordinator, and it is logged.
4. Under **3. Go-live checklist**, tick the first four boxes. The status reads NOT READY until the fourth is ticked, then ready with open items.

## What it does

| Part | What it does |
|---|---|
| The problem and the systems | The four systems, each with its access level and tool |
| Work the queue | Six refills to investigate, and a proposed fix for the stuck ones |
| Go-live checklist | Seven checks, four of them blocking |
| Executive readout | Stuck refills, approvals, causes and estimated minutes saved |
| Engagement plan | Six phases with a deliverable for each |
| Audit log | Investigations and approvals chained by hash |

## Why it is built this way

- **The four system tools only read.** They return the order, coverage, fill and contact. The limit: an approval is logged, and no record in the four systems changes.
- **Rules name the cause.** They are tried in a fixed order: shipped, unsigned, not eligible, authorization expired, missing diagnosis, address mismatch. The limit: the first match wins, so a second fault is not reported.
- **Approval needs the proposed role.** A wrong role or an empty name is refused. The limit: both are whatever is sent, there is no sign-in, and the log keeps the role but not the name.
- **Traces are partly masked.** The patient number in each call is masked, and a masking step replaces phone numbers like 555-0101 in results. The limit: addresses, prescriber names, drugs and diagnosis codes are shown.
- **The log is chained.** Each row after the first holds a hash of the row before it. The limit: there is no secret key, and it lives in memory.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-system-agent-integration-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[agent.py: tools, masking, rules]
  G --> S[(Invented records in systems.py)]
  A --> S
  A --> E[engagement.py: phases and checklist]
  A --> L[audit.py: hash chain]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| Data | Invented records written in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn hsdesk.api:app --port 8080
```

## Technical details

- **No model:** no language model is called. The diagnosis is rules.
- **Data:** six refills, one of which has already shipped. The date in the app is fixed at 2026-12-14.
- **Interfaces:** the record systems are stand-ins; no health data standard is implemented.
- **Estimate:** minutes saved is a fixed planning figure per cause, not a measurement.
- **Sessions:** each page load is a new session in memory, with at most 200 kept.
- **Tests:** pytest covers the causes, masked traces, approval roles, the checklist, the audit chain and the readout.
- **Not included:** real system connections and sign-in.
