# Chronic Care Agent API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://chronic-care-agent-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A care team wants an AI agent to write check-in messages to patients with a chronic disease, with
a clinician in charge. This is the backend for it. It pulls readings from a health record service
that sometimes fails, holds back values that cannot be right, decides in code what is urgent, and
asks a clinician to sign off on each message.

**Live demo: [chronic-care-agent-api.demo.tanglement.ai](https://chronic-care-agent-api.demo.tanglement.ai)**

All patients and readings are invented.

![A synced patient with an urgent flag and two readings held back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chronic-care-agent-api/docs/main.webp)

## Try it

1. Press **Priya Raman · type 2 diabetes**. The page flags a glucose of 48 mg/dL as urgent. On the first try after a restart, the health record service fails twice and answers on attempt 3.
2. Press **Sam Whitfield · type 2 diabetes and hypertension**. Two readings are held back with a reason: a glucose of 5000, and one in the wrong unit. A high blood pressure is flagged as urgent.
3. Press **Draft message**. A short note appears under **3 · Clinician review**. The line below it shows the model's label, or **safe template** with the reason no model text was used.
4. Press **Edit to add “double the dose”**. The safety check refuses the edit.
5. Press **Approve**. The note is marked approved. The **Audit trail and request log** lists the sync, the draft and the decision.

## What it does

| Part | What it does |
|---|---|
| Pick a patient and sync | Reads the patient and observations, with up to four attempts |
| Draft the check-in message | Asks a model for wording, or fills in a template |
| Clinician review | Approve or reject a pending draft. A third button tries one fixed unsafe edit, which is refused. Other edits go through the API |
| Audit trail and request log | The latest 60 events, each with a request id |
| `/docs` and `/metrics` | The typed API, and counters as plain text |

## How the AI is kept honest

- **Code decides what is urgent.** Fixed limits are compared with the latest reading of each kind, before a draft is asked for. The model gets the result and cannot change it. The limit: only the latest reading counts, so a low glucose is no longer flagged once a newer normal one arrives.
- **A model draft is checked before it is kept.** Listed dosing words, listed comforting words on a flagged patient, more than 90 words, or a number whose digits are not in the flag text send it back to the template. The limits: the flag text includes dates. For a reading of 48 taken in 2026, "your glucose was 26" got through in our test. So did "Take two extra tablets tonight". The clinician still has to read each draft.
- **A clinician's edit passes the same check.** An edit that fails is refused and the draft stays pending. It has the same limits.
- **A decision sends no message.** It records the text, the status and the reviewer in memory, and there is no sending code. The limit: the page fills in one fixed reviewer name, so the log does not prove who decided. The urgent label does not restrict who may approve.
- **Doubtful readings are held back.** An unknown code, a wrong unit or a value outside a plausible range is listed with its reason and left out. The limit: a wrong value inside the range is accepted.

![A drafted message in the review queue, with its source and the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chronic-care-agent-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> Y[Sync: retries and reading checks]
  Y --> H[Simulated FHIR service]
  F --> R[Urgency rules]
  F --> A[Agent: draft and safety check]
  A -->|optional| M[Chat model endpoint]
  F --> S[(Patients, reviews and events in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic models |
| Data | Python dictionaries in memory, no database |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL`, optional |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/chronic-care-agent-api
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn ccapi.api:app   # http://localhost:8000
```

## Technical details

- **Model:** without `LLM_GATEWAY_URL` the template is used and the draft says so. `LLM_MODEL` can name a model. The request carries no API key.
- **Privacy:** with a model set, the patient's first name, condition and flagged findings go to that endpoint, with the visitor's network address in a header.
- **Retries:** the four attempts follow each other without a pause. After the last one the API answers 502.
- **State:** visitors share it. A restart or `POST /api/reset` clears it, and the page has no button for that.
- **Tests:** they cover the retries, held readings, urgency, draft rejection, the review flow, the edit check and the metrics. The model is replaced by fixed replies.
- **Limits:** no sign-in, no real health record connection and three sample patients. This is not a medical device.
