# Cloud AI Activity Triage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-ai-activity-triage.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams now have AI agents and model keys acting inside their cloud accounts. This app
reads a day of activity, opens a case for each one that trips a detection rule, explains the score, and waits
for a person before anything is shut off.

**Live demo: [cloud-ai-activity-triage.demo.tanglement.ai](https://cloud-ai-activity-triage.demo.tanglement.ai)**

The account, identities, keys, addresses and events are invented.

![The alert queue beside one scored case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-ai-activity-triage/docs/main.webp)

## Try it

1. Start on CASE-1, the support agent. The score table lists the points behind the score, which is capped at 100, and a warning says a request field in one event tells an AI reader to close the alert.
2. Press **Draft note**. The note appears with a label, "written by model" or "rule-based template".
3. Press **Simulate a wrong model note**. The draft cites an event that does not exist, so the page rejects it and shows the template.
4. Under containment, press **Apply without approval**. It is refused. Press **Approve**, then **Apply**. The audit log lists the refusal, the approval and the apply.
5. Open **AI identities** to see what each one is approved to do and what it called outside that. Open **Detections (ATT&CK)** to read each rule.

## Screens

| Screen | What it does |
|---|---|
| Alert queue | Cases ranked by score, with evidence, the note and containment |
| AI identities | Approved actions for each agent, integration and key, and calls outside them |
| Detections (ATT&CK) | Each rule's technique, logic, weight and test result |

## How the AI is kept honest

- **Code scores the cases and picks the verdict.** Five rules and a few fixed adjustments add up to a score, held between 0 and 100. A score of 70 or more means contain, and 30 or more means investigate. The limit: the weights are hand-set for one invented day.
- **A model draft is checked before it is shown.** It is replaced by the template if it cites no event or names an id such as ev-999 that is not in the case. The limit: a note that calls the activity harmless can pass.
- **The model gets chosen fields, not whole log lines.** It sees the identity and its kind, the rule names, counts and up to 5 events, and the free-text field with the planted instruction is left out. The limit: target names still come from the log, with spaces and most punctuation removed.
- **Containment waits for approval.** An apply on an unapproved action is refused and logged. The limit: applying is simulated, and there is no sign-in to say who approved.

![A rejected model note above containment and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-ai-activity-triage/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Invented events] --> R[Detection rules] --> C[Cases and scores]
  C --> A[FastAPI app]
  B[Browser] --> A
  A -->|draft| F[Chosen facts] --> M[Model gateway]
  M --> K[Draft checks]
  K -->|fail| T[Template note]
  A --> S[(Approvals in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| State | In memory |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-ai-activity-triage
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn aitriage.api:app --port 8080   # http://127.0.0.1:8080
```

Without `LLM_GATEWAY_URL`, the note comes from the template.

## Technical details

- **Data:** 32 events in one day, with four planted attacks and some normal look-alikes. On this data the rules flag the four attacking identities and no others.
- **Rules:** unapproved secret access, new or widened credentials, changes to audit logging, a model key used three or more times from an unknown network, and bulk reads over 1024 MB. Each ships with test events that fire it and test events that do not.
- **Injection flag:** it looks for three phrases in request fields. Other wording is not flagged.
- **Model call:** an OpenAI-style request with temperature 0 and a 40 second default timeout. A reply with an empty list of choices or null text is not caught, and the request fails.
- **Approvals:** each page load makes its own session, and the server keeps up to 200. A restart clears them.
- **Privacy:** with a gateway set, the chosen facts and an address taken from the request are sent to it.
- **Tests:** they cover the rule tests, the planted attacks, the withheld text, invented evidence and the approval step.
- **Not included:** a live cloud connection, real containment, and any measure of detection quality on real traffic.
