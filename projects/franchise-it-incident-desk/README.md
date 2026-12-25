# IT incident desk for a franchise network

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://franchise-it-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

The help desk of a franchise network has to decide fast how bad a ticket is, who owns it and
whether the other franchisees should be told. This app works that out from a few facts on the
ticket. For an open ticket it shows each check and lists the next steps.

**Live demo: [franchise-it-incident-desk.demo.tanglement.ai](https://franchise-it-incident-desk.demo.tanglement.ai)**

The network, its locations and the tickets are invented.

![A point of sale outage triaged as P1 with its checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/franchise-it-incident-desk/docs/main.webp)

## Try it

1. Pick "Point of sale down at many locations" and press **Run it**. It comes out P1, owned by the vendor, with a message to all franchisees and a response clock of 15 minutes.
2. Pick "Staff entered a password on a fake page" and press **Run it**. It is a P1 security incident, and franchisees are not told yet.
3. Pick "Receipt printer sync fails again" and press **Run it**. It is P4, but a problem record is required.
4. Press **Open the incident (simulated)**. A row appears in the audit table.
5. Under **Bad proposals**, press "Call the POS outage P3". It is rejected with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Six sample tickets, among them a security report, an access request and a resolved one |
| Incoming ticket | The facts of the ticket, with **Run it** and **Ask the model first** |
| Result | For an open ticket: the proposal, the checks, the next steps and approve or reject |
| Bad proposals | Six wrong answers written by hand, each with its reason for rejection |
| Audit | The last 50 approvals and rejections |
| Eval (offline, reproducible) | The sample tickets and the bad proposals, each marked against its expected outcome |

## How the AI is kept honest

- **The model proposes and code decides.** Code recomputes category, priority, owner, communication, response time and problem record. A model proposal that differs on one of them is not used. So the model cannot improve the result, and it reads facts already set on the ticket, not free text.
- **Who gets told is checked too.** A security ticket goes to executives and security, so a proposal to message all franchisees is rejected. No message is sent anywhere.
- **A resolved ticket opens nothing.** The model is not asked. The app knows it is resolved from the ticket's type field, not from reading the text.
- **Repeat faults need a problem record.** It is required from three earlier occurrences. The count is a number written on the ticket; no history is searched.
- **A missing model does not stop triage.** If no gateway is set, the call fails, or the reply holds no JSON object, the page says so and shows the code's answer. Some malformed replies, such as null content, are not handled and the run fails.

![The six wrong proposals panel with one rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/franchise-it-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py: FastAPI]
  A --> E[engine.py: run and check]
  E --> D[domain.py: tickets, matrix, checks, steps]
  E -. optional .-> L[llm.py: gateway]
  A --> V[evaluate.py: eval]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with inline script |
| AI | A gateway set by `LLM_GATEWAY_URL`, optional |
| State | In memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/franchise-it-incident-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

## Technical details

- **Priority matrix:** impact is 3 at 25% or more of 180 locations, 2 at 5% or more, else 1. Urgency is 3 when orders or payments are blocked with no workaround, 2 when one of those holds, else 1. A sum of 6 is P1, 5 is P2, 4 is P3, lower is P4.
- **Exceptions:** security tickets are P1 and access requests are P4.
- **Response targets:** P1 15 minutes, P2 60, P3 240, P4 1440.
- **Privacy:** state is in memory and the audit list is shared by all visitors. With a gateway set, **Ask the model first** on an open ticket sends it the ticket text and the visitor's address, forwarded or direct.
- **Eval:** the cases were written for this project, so it tests the rules and not accuracy on real tickets.
- **Limits:** approving changes nothing outside the app, and a restart clears the audit list. After 200 stored runs, run ids repeat, so an approval can land on a newer visitor's run.
- **Not included:** ticket intake, login, a real ticketing system and message sending.
