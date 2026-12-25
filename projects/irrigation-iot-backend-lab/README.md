# The backend behind a connected sprinkler controller

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://irrigation-iot-backend-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

A sprinkler controller in a yard and a phone app in someone's hand depend on one backend. This lab
simulates that backend in one process: the requests an app would send, the messages the device
would send, the alarms that fire when something is wrong, and the infrastructure files for it.

**Live demo: [irrigation-iot-backend-lab.demo.tanglement.ai](https://irrigation-iot-backend-lab.demo.tanglement.ai)**

The controller and its readings are invented. Nothing here calls AWS, and no model is used.

![The guided walk with its numbered steps and responses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/irrigation-iot-backend-lab/docs/main.webp)

## Try it

1. Press **Run the 3-minute walk**. Numbered steps appear, each with its response.
2. Read the first five: a controller is registered, a repeat is refused with 409, a bad id with 400, a watering run is accepted with 202, and zone 9 is refused with 422.
3. Next the device reports the run, so nothing is left pending. A redelivered reading adds no row, while a bad reading and an unknown device are recorded in the dead-letter list.
4. The alarms step shows low battery, water flowing with the valve closed, dry soil and dead letters.
5. The last step, **Terraform review**, lists the resources it found.

## What it does

The app is one screen with one button.

| Part | What it does |
|---|---|
| REST | Register a controller and set a schedule |
| IoT Core | Topic filters, a device shadow and a rule that stores readings |
| Operations | Alarms on the stored data and a review of the Terraform |

## Why it is built this way

- **A redelivered reading with a normal timestamp is stored once.** Readings are keyed by device and timestamp. Limit: a second, different reading with the same timestamp is dropped too.
- **A failed rule is recorded.** The dead-letter list gets the topic and the error, and with ordinary readings a non-empty list raises an alarm. Limit: the reading itself is not kept there.
- **The Terraform is compared with the app.** The review checks a Lambda and log group for each route and matching thresholds for four alarms. Limit: it reads the files as text and applies nothing.

![The alarms that fire after a low battery and a bad reading](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/irrigation-iot-backend-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[App request] --> G[Route table] --> H[Handlers] --> S[(In-memory tables)]
  D[Device message] --> I[Topics, shadow, rules] --> H
  S --> M[Alarm checks]
  I --> M
  T[Terraform files] --> R[Review]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI |
| Simulation | Handlers, routing, topics and alarms in the project |
| Infrastructure | Terraform files, reviewed and not applied |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/irrigation-iot-backend-lab
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn iotlab.api:app --port 8000
```

Then open http://127.0.0.1:8000 in a browser.

## Technical details

- **Some endpoints:** `/api/devices`, `/iot/publish`, `/iot/shadow/{thing}`, `/iot/log`, `/monitoring/alarms` and `/infra/review`.
- **Privacy:** there is no sign-in. Visitors share one set of tables, and each walk starts them again.
- **Tests:** they cover topic matching, the shadow difference, bad input, repeated readings, dead letters, alarms, a changed Terraform threshold and the walk over HTTP.
- **Not included:** AWS calls, device certificates in use, a database and a phone app.
