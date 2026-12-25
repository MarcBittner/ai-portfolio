# Sculpture Fleet Health Board

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Controllers that drive moving sculptures sit on other people's networks and report home.
This board shows which ones went quiet or need a new certificate, which layer of a broken
piece failed, and whether a software release is safe to send to the rest.

There is no live demo at present; it runs on your machine. The fleet and its data are invented.

![The board with sites, incidents and certificates](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sculpture-fleet-health-board/docs/main.webp)

## Try it

1. Start the app and open it. The board shows 240 controllers at eight sites, and the hotel site has stopped calling home.
2. Under "Something broke", pick the hotel incident and press **Find the failed layer**. The answer is the client's network, with three log lines and a recommendation.
3. Read "Certificates running out": each row says whether to renew now, wait for the site or send a person.
4. Choose release 2.9.0 and press **Roll to canary**. It fails on the ARM controllers and is rolled back.
5. Choose 2.8.1, press **Roll to canary**, then the next two buttons. 173 controllers end on the new release and the page says why 67 were held back.

## What it does

| Part of the page | What it does |
|---|---|
| Site tiles | One square for each controller, marked healthy, expiring, faulty or silent |
| Something broke | Six invented incidents, each with log lines and a failed layer |
| Certificates running out | Controllers with 30 days or fewer left, and what to do |
| Update the fleet | Canary, then a quarter of eligible controllers, then the rest of them |

## How the AI is kept honest

- **A model's layer is used only if the telemetry rules agree.** The model reads the log lines; rules read the controller's numbers. The rules are hand-written for these faults.
- **Cited log lines have to exist.** An answer citing a line that is not there is refused. The check does not ask whether the line supports the layer.
- **The recommendation is the written playbook for the layer.** The model's own sentence is shown under it, labelled as a suggestion, cut to 400 characters and then checked for length and question marks.
- **The rules read from the outside in.** An unreachable controller is judged on its certificate and its neighbours, not its motors. For a silent controller with a valid certificate, more than half its site with the tunnel down is read as the venue's network.
- **Risky controllers are left alone.** Updates skip those not calling home, with an open fault, with a certificate under 14 days, or in show hours. Show hours are a fixed flag in the invented data.

![A release failing on the canary controllers and being rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sculpture-fleet-health-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Invented fleet telemetry] --> R[Layer rules] --> B[Board]
  L[Log lines] -->|if configured| M[Model gateway]
  M --> C[Three checks]
  R --> C --> B
  F --> U[Canary and rollout rules] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | A gateway set with `LLM_GATEWAY_URL`; rules only without it |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/sculpture-fleet-health-board
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn fleet.api:app       # http://127.0.0.1:8000
```

## Technical details

- **Canary:** one eligible controller per site, preferring ARM or x86 by the site's place in the list. A site with no eligible controller is skipped.
- **Rollout:** each request is computed afresh and nothing is saved, so no release is really installed.
- **Model checks:** the layer matches, the cited lines exist, and the recommendation, after that cut, is at least 20 characters with no question mark.
- **Simulated:** the controllers, the VPN, the certificates, the soak results and the memory leak in release 2.9.0.
- **Not included:** real devices, a certificate authority, a database or sign-in.
