# Hospital Operations Assistant Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hospital-ops-assistant-workbench-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A hospital wants an assistant that books referred patients, and needs to know it will not break.
This app ranks workflows, runs a referral call that code controls, and tests two versions of it.

**Live demo: [hospital-ops-assistant-workbench-demo.tanglement.ai](https://hospital-ops-assistant-workbench-demo.tanglement.ai)**

The hospital, patient, openings and systems are invented, and nothing is really booked or sent.

![The scheduling conversation beside the record of what the assistant did](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-ops-assistant-workbench/docs/main.webp)

## Try it

1. On **1 · Find the workflow**, referral scheduling ranks first. Untick **Patient text messaging** and all five workflows show as blocked.
2. Open **2 · Run it**. Press **yes**, then **03/14/1962**. Type 2 and press **Send**, then press **yes**. The patient is booked.
3. Press **Restart**, pick v1 under **Agent version**, press the "yeah that’s me" button twice, and it hands off to staff. Pick v2 and press it once: it asks for the date of birth.
4. Press **Restart with booking system down** and book again. The failed call is shown and the patient is told the team will call.
5. Open **3 · Tune it**. Version v1 passes 58% of 12 scripted conversations and v2 passes 100%, with 0 regressions.

## Screens

| Screen | What it does |
|---|---|
| 1 · Find the workflow | Lists five workflows, ranks the ready ones by staff hours saved and risk, and marks the ones missing a system |
| 2 · Run it | Plays the referral call, showing the step, the intent, the simulated system calls and a live monitor |
| 3 · Tune it | Runs the scripted conversations on both versions, lists replies v1 did not understand, and replays a conversation on both versions |

## How the AI is kept honest

- **Code moves the conversation.** Its steps are greet, date of birth, offer, preference and confirm, and code picks which comes next. The limit: the browser holds the unsigned conversation state, so a hand-made request can skip the date of birth check.
- **The model may only label a reply.** It is asked when v2 does not understand, and a word the current step does not accept is thrown away. A date or slot number is not taken from it. The limit: a wrong label of yes at the confirm step books the opening.
- **The pass rate is measured.** The third screen runs the scripted conversations when you open it, without the model. The limit: they were written alongside the two versions, so 100% says nothing about real callers.

![The pass rates of both versions and the table of scripted conversations](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-ops-assistant-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> E[Conversation steps in code]
  E -->|unclear reply in v2| G[Model gateway, optional]
  G -->|one label| E
  E --> S[Simulated booking and referral calls]
  A --> T[Scripted test runs]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic, Uvicorn |
| Screen | One HTML page with its own script, no framework |
| AI | An optional model reached through a model gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn opsflow.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to the address of the model gateway to turn on the model. Without it, code answers alone.

## Technical details

- **Privacy:** there is no sign-in. The last 300 turns are kept in memory with the text cut to 80 characters. `/api/monitor` has no sign-in and lists recent unclear replies. Do not type real details.
- **Model:** when configured, up to 200 characters of an unclear reply and the visitor's address go to the gateway.
- **Data:** five workflows, five openings and one patient, all written in `data.py`. The hours saved are estimates from invented volumes.
- **Code:** `engine.py` holds the steps and intent rules, `evaluate.py` the test runs, `opportunities.py` the ranking.
- **Tests:** they cover booking, the urgent and identity paths, the model label guard, the scripted runs and the ranking.
- **Not included:** real calls, texts or booking, and storage beyond memory.
