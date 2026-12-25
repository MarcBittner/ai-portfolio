# Putting an agent into a health system, step by step

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://healthcare-agent-engagement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Some specialty drug refills miss their ship date, and the reason is spread across four
systems. This app is for the engineer who brings an agent in to find it: it works out the
cause, asks a named role to approve the fix, and follows the project from first demo to
after launch.

**Live demo: [healthcare-agent-engagement-desk-demo.tanglement.dev](https://healthcare-agent-engagement-desk-demo.tanglement.dev)**

The client, patients, prescribers and records are invented.

![The refill queue with one stuck refill diagnosed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/healthcare-agent-engagement-desk/docs/main.webp)

## Try it

1. In the refill queue, press **Investigate** on the first patient. You see each call to the four systems, with the patient number masked, and the cause: authorization expired.
2. Type a name in **Approver name**, then press **Try approving as the wrong role**. It is refused. Press the approve button for the prior-auth pharmacist, and it is logged.
3. Press **Confirm inventory**, then **Use recommended options for open decisions**, then **Run contract checks**. The design review reads DESIGN READY and four of four checks pass.
4. Under go-live readiness, tick the first four boxes. The status reads NOT READY until the fourth, then ready with open items.
5. Press **C-suite steering committee**. A meeting brief is written from what you just did.

## What it does

| Part | What it does |
|---|---|
| Pre-sales demo | Six refills in a queue; investigate one and approve a fix where it proposes one |
| Requirements | The four systems, their interfaces and owners, confirmed by a button |
| Solution design | A data flow diagram and five design decisions, each with an option that fails the review |
| Go-live readiness | Seven checks, four of them blocking |
| Post-launch readout | What was stuck, how many fixes are approved and the causes found |
| Client session | A brief for one of three audiences |

## Why it is built this way

- **The four system tools only read.** They return the order, coverage, fill and contact. The limit: an approval is recorded, and no record in the four systems changes.
- **Approval needs the proposal's role.** An approval without that role and a name is refused. The limit: both are whatever is sent, with no sign-in, and the log keeps the role but not the name.
- **The cause comes from rules over the four reads.** They are checked in a fixed order: shipped, unsigned, not eligible, authorization expired, missing diagnosis, address mismatch. The limit: the first match wins, so a second fault is not reported.
- **Traces are masked before they are returned.** Patient numbers, the listed addresses and phone numbers of the form 555-0101 are replaced in tool results. The limit: prescriber names, drugs and diagnosis codes are shown.
- **The server works out each gate.** It reads what was done in your session. The limit: the go-live ticks are your own claim, and the audit chain has no secret key.

![The engagement after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/healthcare-agent-engagement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[agent.py: read tools, masking, rules]
  G --> S[(Invented EHR, claims, pharmacy, CRM records)]
  A --> D[design.py and engagement.py: decisions and gates]
  A --> R[session_brief.py]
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
uvicorn hcedesk.api:app --port 8080
```

## Technical details

- **No model:** no language model is called. The diagnosis is rules.
- **Interfaces:** the four systems are invented records labelled with the interface each would use, such as FHIR R4, X12 and NCPDP SCRIPT. No such interface is implemented.
- **Estimate:** the minutes saved in the readout and brief are a planning figure per cause, not a measurement.
- **Sessions:** each page load is a new session held in memory, with at most 200 kept, so a reload starts over.
- **Contract checks:** each read tool is called on one sample patient; a listed set of fields must come back and the shown result must hold none of that patient's identifiers.
- **Tests:** pytest covers the causes, masking, approval roles, the go-live rule, the audit chain and the brief.
- **Not included:** real system connections and sign-in.
