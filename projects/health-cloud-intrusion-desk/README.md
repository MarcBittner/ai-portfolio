# Intrusion response desk for a therapy service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://health-cloud-intrusion-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A support laptop runs a fake invoice viewer, and later that morning a copy of therapy session
notes is shared with a stranger. This app shows a security responder how the attack is
caught, what to do about it, and which rule would have stopped it sooner.

**Live demo: [health-cloud-intrusion-desk.demo.tanglement.ai](https://health-cloud-intrusion-desk.demo.tanglement.ai)**

Every company, person, account, address and event is invented.

![The incident timeline and the guardrail replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-cloud-intrusion-desk/docs/main.webp)

## Try it

1. Read the table under **The incident, joined across laptop, network and cloud**. It lists eight events from two identities, five of them with an alert.
2. Under **Where the architecture is exposed**, tick `The organisation audit trail cannot be stopped`. The attack now stops at event E08, and the page says patient data stays inside.
3. Also tick `Production roles only from a company-managed network`. The attack now stops earlier, at event E05.
4. Press **Draft update**, then **Simulate a wrong model draft**. The second shows a rejected draft, the reasons, and a safe text written by rules.
5. Press **Disable the new svc-reporting key** with the box empty, and the request is refused. Tick **I am the incident commander** and press it again for a simulated result.

## What it does

| Part | What it does |
|---|---|
| The incident, joined across laptop, network and cloud | Shows the alerts and the events around them as one timeline |
| Where the architecture is exposed | Replays the attack with guardrails switched on, each with its cost |
| Tell engineering and compliance | Drafts an update and checks a model draft before using it |
| Contain it, with approval | Simulates containment steps behind a commander tick box |
| Detections as code | Lists each rule, its test count, its technique and what it misses |

## How the AI is kept honest

A model only drafts the update. Without a model gateway, rules write it, and the line under the text says so.

- **A model draft has to cite the snapshot sharing.** A draft that leaves it out is replaced by the rule text. The limit: this shows the id is there, not that the sentence around it is true.
- **A detection ships with its tests.** Each of the five rules holds events that must fire it, events that must not, and a note on what it misses. The limit: the examples are few and were written with the rules.
- **Ordinary work is part of the replay.** The replay also tries the ticked guardrails on the ordinary events, and in this data it reports none blocked. The limit: the day holds only six ordinary events, and the replay runs a Python rule, not the policy sketch shown beside it.

![A wrong model draft rejected, with the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/health-cloud-intrusion-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> E[Fourteen invented events]
  E --> D[Detections] --> I[Incident]
  E --> R[Guardrail replay]
  A --> N[Update writer]
  N -->|optional| G[Model gateway]
  N --> C[Draft checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat gateway, set by `LLM_GATEWAY_URL` |
| Storage | No database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model gateway is optional.

```bash
cd projects/health-cloud-intrusion-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn intrusiondesk.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Grouping:** the link from the new `svc-reporting` identity back to `sam.ortiz` is written by hand in the data. The app does not work it out from the events.
- **Severity:** the incident is SEV1 when its timeline holds patient data, and SEV2 otherwise.
- **Replay:** once one attack step is blocked, the later attack steps are marked as never happening.
- **Approval:** the server accepts a containment step when the request carries the commander value. There is no sign-in, so this shows the flow and protects nothing.
- **Privacy:** the app has no database and writes no files of its own. When a gateway is set, it receives four of the five alert lines and, if the request carries an `x-forwarded-for` header, the first address in it.
- **Model replies:** with no gateway set, rules write the text. A badly written gateway address or a reply in an unexpected shape can still cause an error.
- **Data:** one fixed day of fourteen events, five detections and four guardrails.
- **Tests:** pytest covers the detections, the incident, the replay, the draft checks and the containment refusal.
- **Not included:** real log collection, real cloud calls and real containment. The policy sketches show intent and are not ready to apply.
