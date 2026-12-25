# Detection Blind Spot Watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://detection-blind-spot-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A security team cannot tell a quiet night from a detection that stopped receiving its events.
This app counts the events from three customers' sensors, shows which attack detections are
blind, and tests a fix for noisy alerts before it goes live.

**Live demo: [detection-blind-spot-watch.demo.tanglement.ai](https://detection-blind-spot-watch.demo.tanglement.ai)**

All customers, users, hosts and events are invented.

![Lost events, the event ledger and the coverage grid per customer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-blind-spot-watch/docs/main.webp)

## Try it

1. Read the top row: 48 events lost, detections working 6 of 9, real attacks alerting 0 of 3 and 9 false alerts.
2. In the event ledger, press **Re-read the missing range from the sensor's local buffer**, **Map the renamed field in the parser and replay the dead letters** and **Restart the connector and backfill from the provider**. The three hidden attacks appear.
3. Press **Ignore anything named vaultsync.exe**. It is blocked, because an attacker could rename a tool to that.
4. Press **Ask a model to propose the fix**. The proposal runs through the same tests. With no model configured, a template is shown instead.
5. Press **Run in shadow beside the live rule**, read the effect per customer, then **Approve and ship to all customers**. The false alerts drop to 0.

## What it does

| Part | What it does |
|---|---|
| Event ledger | Sent, parsed, dead-lettered and missing counts for each customer feed, with a repair button for each fault |
| ATT&CK coverage per customer | Marks a detection blind where its feed has lost events |
| Alerts reaching the SOC | Lists alerts and marks each as a real attack or a backup tool false alert |
| SOC escalation to shipped fix | Tests an exclusion, runs it in shadow and ships it |

## How the AI is kept honest

- **Tests decide, whoever proposes.** An exclusion may use only the process, signer and path fields. It must pass five hand-written events and a replay of the day. The limit: an attack those events do not describe could still slip through.
- **Shipping follows a passed test and a shadow run.** Taken one request at a time, the server refuses to ship without them; overlapping requests can get around this. The limit: approval is one button press, with no sign-in and no second person.
- **The replay only sees events that arrived.** Before the repairs no real attack is in the data, so the check that no real alert disappears passes trivially. The hand-written events still apply. Repair first.
- **Loss is counted from sequence numbers.** Each feed's numbers are compared with the last one the sensor sent, so a missing tail shows. The limit: the demo trusts that last number.

![An exclusion by file name blocked by the regression tests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-blind-spot-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Seeded day of events] --> P[Delivery with three faults]
  P --> L[Ledger and coverage]
  P --> R[Detection rules]
  A[FastAPI app and page] --> L
  A --> R
  A --> G[Gate: tests and replay]
  G -. on request .-> M[Model gateway]
  G --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, one static page |
| Server | Uvicorn |
| State | In memory, no database |
| AI | Optional chat endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest, plus ruff for linting |

## Run it

Needs Python 3.11 or newer and git.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/detection-blind-spot-watch
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn blindspot.api:app --port 8080
```

## Technical details

- **Detections:** three rules, each mapped to an ATT&CK technique: credential dumping from LSASS memory, MFA push fatigue and cloud audit logging switched off.
- **Faults:** a queue drops a range of events, a renamed field sends events to the dead-letter store, and a connector stops delivering.
- **Model:** it gets a fixed instruction, the escalation text and an example reply. A text reply with no JSON object leads to the template. Some malformed replies fail the request.
- **Privacy:** no sign-in. Each page load gets a new random visitor id, so a reload starts over. State is in memory. Asking the model sends that prompt and your address as read from a request header.
- **Data:** one invented day with 60 events in each of nine feeds. Real and false labels come from a fixed rule about the backup tool.
- **Limits:** repairs are simulated and matching is exact values, not a query language.
- **Tests:** they cover the ledger balance, the coverage before and after repair, the gate, a rejected model proposal and the order of shipping.
- **Not included:** real collectors, sensors or a SIEM connection.
