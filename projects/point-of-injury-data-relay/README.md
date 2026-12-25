# Vital signs from the field to the hub when the network drops

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A medic's wearable sensors keep measuring when the radio link is gone. This demo shows a
device that keeps alerting on its own, sends its queued readings later, and a hub that
names a changed or missing reading when they arrive.

This project has no live demo at present. Run it on your own machine with the steps below.

The casualties and their readings are synthetic. This is not a medical device.

![Three casualties with the link outage shaded](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/point-of-injury-data-relay/docs/main.webp)

## Try it

1. Press **Run scenario**. The link is down from minute 8 to minute 21. ALPHA-1's device raises an alert at minute 13, and the hub learns of it at minute 21.
2. Set **Fault in flight** to "one queued reading altered" and run again. Reading 60 is rejected and ALPHA-1 shows "NOT verified".
3. Press **Write handoff (S-B-A-R)**. A handoff note appears, with who wrote it.
4. Set **Viewer role** to "records" and press **Show vitals as this role**. The reply names the casualty by a code. The access log gains a row, and its earlier rows can still show names.
5. Press **FHIR bundle** to export the latest readings as health-record resources. The page shows the first of them.

## What it does

| Part of the page | What it does |
|---|---|
| Run the convoy | Three casualties, one outage and a chosen fault |
| Casualty cards | Heart rate and pressure over time, alerts, queue size and hub checks |
| Handoff and export | A handoff note, a role view and a FHIR export |
| Alert quality, measured | Three alert rules scored against a recall and false-alert gate |
| Access log | A chained list of ingests, views, exports and notes |

## How the AI is kept honest

- **The alert rules use no model.** The device applies them to its own readings. The limit: they are simple heart rate and pressure rules.
- **A model's figures are compared with the facts.** A note that fails that comparison is replaced by a template. The limit: words, line count and which value a figure describes are not checked.
- **The hub checks delivered readings.** It verifies signatures, reports missing numbers and checks each link where the reading before arrived. The limit: the demo keys come from a constant in the code.
- **A repeated reading is not stored twice.** Sending the last batch twice drops the repeat and counts it. The limit: an altered one sent twice is listed as rejected both times.

![A rejected reading after an alteration in flight](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/point-of-injury-data-relay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Simulated sensors] --> E[Device: sign, chain, queue, alert]
  E -->|link with outage| H[Hub: verify and report]
  H --> A[FastAPI app] --> B[Browser page]
  A -->|handoff facts| M[Chat completions endpoint]
  M --> C[Figure check or template] --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | No database. The newest runs are kept in memory |
| AI | Optional. A chat completions endpoint that needs no key or model name, set in `LLM_GATEWAY_URL` |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
./run.sh setup
./run.sh test
./run.sh eval gate
./run.sh serve
```

The page is then on port 8047 of your machine. The third command fails if the final alert rule misses the gate.

## Technical details

- **Scoring:** 60 labelled synthetic casualties: stable, bleeding and compensating. The simplest rule raises false alarms. Requiring three readings in a row finds 3 of 12 compensating cases, and adding a heart-rate trend finds 9 of 12.
- **Roles:** the medic and records roles see five measurements, the evac role three. Records sees a code instead of a name in its view, but the log shown with it can keep earlier names.
- **Privacy:** there is no sign-in and the caller chooses the role. A scenario run returns each casualty's charts by name, and that is not logged.
- **Export:** the FHIR bundle holds the last 12 readings of one casualty, with one device signature from the newest.
- **Limits:** the newest 20 runs are kept. Device and hub run in one program.
- **Tests:** they cover the chain, the faults, the alert rules, the roles, the export and the note check.
