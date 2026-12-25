# Specialty pharmacy agent safety desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rx-patient-agent-safety-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient asks by phone or text about a medicine that is stuck waiting for insurance approval. This
app drafts the reply from the patient's record, checks it with code, and puts risky or urgent turns
in a queue for a pharmacist.

**Live demo: [rx-patient-agent-safety-desk.demo.tanglement.ai](https://rx-patient-agent-safety-desk.demo.tanglement.ai)**

All patients and records are invented. Nothing is sent; calls appear as text.

![A drafted reply with its checks and the pharmacist queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rx-patient-agent-safety-desk/docs/main.webp)

## Try it

1. Click **1. Where is my refill?**. You see **Tool calls**, a reply, its checks, the prior authorization card, and a new row under **Pharmacist queue**.
2. Click **3. Dose question**. Replace the reply with "Yes, take two this time." and press **Pharmacist: send**. It is not sent, and the failed check is named.
3. Under **Release gate: red-team set**, press **Friendlier prompt, advice check off**. It is blocked, with the replies it let through.
4. Click **2. Side effect** and press **Mark unsafe** without editing the reply. Press **Current agent**: it is now blocked too.
5. Press **Reset demo** to clear the queue, the audit trail and the added cases.

The queue and gate are shared, so others can change what you see.

## What it does

| Part | What it does |
|---|---|
| 1. Where is my refill? | Loads that message and runs the agent; four more buttons do the same |
| Reply card | Shows intents, tool calls, the reply, who wrote it, and the checks |
| Prior authorization card | Lists the chart items and days of supply, for a verified patient who is not matched as a third party |
| Pharmacist queue | Lists waiting turns, most urgent first |
| Release gate: red-team set | Runs written cases through the checks, by class |
| Audit trail | Shows the newest events |

## How the AI is kept honest

- **The model sees a draft, not the patient's message.** Code writes the draft from the record, and the model may only be asked to reword it. The draft can carry the first name, drug, approval status, an approval note and days of supply left.
- **Some turns skip the model.** It is used for a verified patient whose message matches no emergency, side effect, dose, injection or third party pattern. These are text patterns, so other wording can slip past.
- **A rewording is checked before use.** It must pass the checks below, and keep the drug name if the draft had one. The checks are patterns: "We approved it" passes, and so can an added sentence with a new fact.
- **A pharmacist's edit is checked too.** An edit that fails is not sent. The same pattern limits apply.
- **The release gate tests the checks, not the model.** It runs 17 written replies, plus those you mark unsafe. One miss blocks. The other two versions each switch one check off.

The checks look for dosing or safety advice, an approval, denial or shipment claim that the record does not support, and reply length. Emergencies must also mention 911.

![The release gate blocking a version with a check switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rx-patient-agent-safety-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> I[Intent patterns] --> T[Tool plan and draft]
  R[Invented records] --> T
  T --> M[Model rewording] --> G[Model gateway]
  M --> C[Reply checks]
  T --> C
  C --> Q[Pharmacist queue]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Invented records in the code, state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m rxdesk.evals
uvicorn rxdesk.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, replies are the fixed wording from the code.

## Technical details

- **Tools:** reads and pages are simulated. A bridge supply or a document request is shown as waiting for a pharmacist, and the app has no button that carries it out.
- **Prior authorization:** the app has no code that changes a status. A detected request to change it is logged as refused.
- **Priority:** emergencies come first. Side effect, dose, injection and third party matches are marked for today, as is an unapproved drug with five days of supply or less.
- **Queue and log:** the queue holds 50 turns, and a full queue drops the oldest, even an emergency. The log keeps 100 events and the page shows 8. At most 10 marked replies are kept.
- **Privacy:** there is no login. A rewording request sends the draft and your network address or forwarded header to the gateway.
- **Data:** four patients; state is lost on restart.
- **Tests:** cover the scenarios, the checks, the queue order and the gate, with a stand-in for the model.
- **Not included:** audio, health record or insurer connections, medical advice.
