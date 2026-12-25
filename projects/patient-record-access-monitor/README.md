# Find chart reads that have no care reason

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-record-access-monitor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A clinic's staff can open many patient charts, and someone has to notice the reads that
had no reason. This app reads two weeks of access logs and groups what looks wrong into a few
ranked cases.

**Live demo: [patient-record-access-monitor.demo.tanglement.ai](https://patient-record-access-monitor.demo.tanglement.ai)**

All staff, patients and records are invented.

![Cases ranked by risk, each with its evidence](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-record-access-monitor/docs/main.webp)

## Try it

1. Open the page. It reads 553 chart accesses and 5 cases to look at, worst first.
2. Press **Explain with AI** on the first case. A second explanation appears if a model answers and passes the check. With no model, or a text that fails the check, the card says it was not used.
3. Press **Looked odd, was fine**. You see a night read after an on-call page, an emergency read with a written reason and a shift cover.
4. Under **Close it**, tick the three boxes. The page shows 55 accesses refused and 0 legitimate ones blocked.
5. Read the scorecard. This monitor catches 5 of 5 planted incidents. An after-hours rule catches 4 and makes a person read 116 log lines.

## What it does

| Part | What it does |
|---|---|
| Cases, worst first | Flagged reads grouped into scored cases, with the evidence and the log lines |
| Looked odd, was fine | Unflagged reads that rest on a break-glass note, a page or a shift cover |
| Close it | Replays the same log with controls switched on and counts refused reads |
| Scorecard on the planted incidents | Compares the monitor with a rule that flags after-hours reads |

## How the AI is kept honest

- **Rules decide what is flagged.** Plain code checks for bulk exports, service accounts out of scope and missing care reasons, and then for a personal link. The model is only asked to explain a case the rules already made. The limit: the rules were written for this invented log.
- **The model's text is checked before it is shown.** It is set aside if it holds a run of digits that is not in the evidence, contains no word of the staff member's name, uses a listed motive or clearing phrase, or runs past 600 characters. The limit: a name word hidden inside a longer word counts, and a number written as a word or "did this on purpose" passes.
- **A care reason counts, the hour does not.** A read is not flagged for being at night. The limit: a care reason does not lift the bulk or scope flags, the records must be right, and any note that starts "break-glass:" is accepted.
- **A control is tried on the log before anyone turns it on.** The replay counts what each would have refused. The limit: it changes no real system, and "legitimate" means a read the monitor did not flag.

![The controls replayed over the same two weeks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-record-access-monitor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  S[Seeded staff, patients, care reasons and log] --> M[Signals, cases and replay]
  A --> M
  A --> X[Explanation and checks]
  X -.->|if configured| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Data | invented records from a fixed seed, held in memory |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the code-written explanation stands and the page says the model was not used.

```bash
cd projects/patient-record-access-monitor
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m pram.evaluate
uvicorn pram.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Privacy:** the model is sent the case title and its evidence, which name the staff member and can name a patient. The caller's forwarded or direct address goes along in an `x-visitor-id` header.
- **Bulk limit:** 15 charts an hour for one person. In the replay all three controls together refuse 43 of the 46 bulk exports.
- **Evaluation:** `GET /api/eval` scores the monitor against a typed list of planted incidents. It is a check on seeded data, not a measure of accuracy on real logs.
- **Model call:** no API key and no model name are sent, so the gateway supplies them. `LLM_TIMEOUT` sets the network timeout in seconds (default 170).
- **State:** model jobs are held in memory, and old ones are dropped as new ones start.
- **Tests:** they cover the planted incidents, the look-alikes, the controls, the text check and parts of the API.
- **Not included:** live log intake, learned baselines, real identity or record system links, and sign-in.
