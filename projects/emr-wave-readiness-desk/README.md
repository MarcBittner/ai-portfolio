# EMR Wave Readiness Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://emr-wave-readiness-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A group of vein clinics is moving to a new electronic medical record (EMR), a few clinics at a
time. If one switches too early, a booked procedure can go ahead without a valid insurer approval.
This page shows which clinics are ready for their date, what stops the others, and how to clear it.

**Live demo: [emr-wave-readiness-desk-demo.tanglement.dev](https://emr-wave-readiness-desk-demo.tanglement.dev)**

All clinics, patients and numbers are invented.

![Go-live waves, with what is in the way of each clinic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emr-wave-readiness-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Six clinics are listed. One is **Ready**, and **Procedures at risk** reads 7.
2. Press **Birch Hollow**, then **Go live**. It is refused, because one procedure has no usable authorization.
3. Press **Copy to new EMR**, then **Go live**. The clinic turns **Live** and a wind-down list for the old EMR appears.
4. Press **Dover Mills**, then **Run again** beside the failed test. It still fails, because the clinic writes free-text notes. Press **Use standard**, then **Run again**, and it passes.
5. Press **Alder Creek**. Type a sentence in **Reason for exception** and press **Approve exception**. The decision appears in the **Decision log**.

## What it does

| Part | What it does |
|---|---|
| Go-live waves | Each clinic with its date, status and what is in the way |
| Vein procedures booked around go-live | The authorization behind each booking, and a button for the fix |
| Data migration counts | Records in the old EMR against the new one |
| Workflow tests | Five checks per clinic, such as a test claim being accepted |
| Workflow standard | How the clinic works against the group standard, step by step |
| Provider training | Who still has to be trained |
| Decision log | The last 12 decisions, newest first |

## Why it is built this way

- **Ready is worked out from the records.** The status comes from authorizations, record counts, tests, training and workflow steps each time the page asks. The limit: those records are only as true as the clicks behind them. **Reload** sets the counts equal, and most tests pass on the second run.
- **The server refuses to take an unready clinic live.** The call answers with the open blockers, whatever the page shows. The limits: the date is not checked, so Cedar Point can go live at once although its wave date is 2027-02-01. A rescheduled procedure outside the 14 day window stops blocking, although its authorization is still missing.
- **An authorization has to fit the procedure.** It counts when it is in the new EMR, has the same procedure code and is valid on the day. Copying is refused for the other faults. The limit: a typed approval number is accepted from four characters up and is not checked with an insurer.
- **A local exception needs a written reason.** Ten characters is the minimum, and ultrasound notes get no exception. The limit: the app checks the length of the reason and not its sense.

![A clinic that was refused go-live, with the blocking procedure and its fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/emr-wave-readiness-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> L[One lock]
  L --> E[Desk: blockers, actions, go-live]
  E --> M[(Clinics, procedures and log in memory)]
  S[Sample data builder] --> M
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Data | Python dictionaries in memory, no database |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/emr-wave-readiness-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn emrwave.api:app   # http://localhost:8000
```

## Technical details

- **Rules:** `engine.py` holds the readiness rules and the actions. `seed.py` holds the sample clinics, the standard and the wave dates.
- **State:** it returns to the sample on restart or reset, and visitors share it.
- **API:** the routes are listed at `/docs`.
- **Tests:** they cover each authorization fault, the refused go-live, the exception rules, and clearing each clinic with the actions on the page.
- **Privacy:** patient names are made up, and the app sends no data to another service.
- **Limits:** no sign-in, so the log does not say who decided. There is no link to a real EMR, insurer or clearinghouse. The 14 day window is a chosen setting.
