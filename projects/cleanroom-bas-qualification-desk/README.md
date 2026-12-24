# Cleanroom Control Qualification Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cleanroom-bas-qualification-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A cleanroom must keep a higher air pressure than the rooms around it, and a change to its control
system needs proof that it still works. This app finds the likely cause of a fault, then takes a
control change through tests, a record of requirements, and release.

**Live demo: [cleanroom-bas-qualification-desk-demo.tanglement.dev](https://cleanroom-bas-qualification-desk-demo.tanglement.dev)**

The plant is simulated and the data is invented. No real site or equipment is connected.

![The pressure trend with an alarm, a likely cause and a work order](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cleanroom-bas-qualification-desk/docs/main.webp)

## Try it

1. Leave **Return damper actuator stuck open** selected and press **Inject fault and trend 15 minutes**. The page shows an alarm, the likely cause, the readings behind it and a work order.
2. Select **Room pressure transmitter drifting high** and press the button again. The transmitter still reads 15 Pa, but the reference gauge reads 7 Pa.
3. Press **Execute all protocols**. Five tests run and pass.
4. Press **Remove the door interlock**, then **Release change**. The earlier results are stale, so release is refused. Press **Execute all protocols** again: test **OQ-04** fails.
5. Press **Reject change**, **Soften the pressure loop (lower gain)**, **Execute all protocols** and **Release change**, in that order. The change is released, and the audit trail lists the steps.

## What it does

| Part | What it does |
|---|---|
| Maintain | Runs 15 simulated minutes with one of five faults and shows the trend, alarms, likely cause and point values |
| Commission | Runs one installation test and four operating tests, and records what each one saw |
| Change control | Opens one of four sample changes, then releases or rejects it |
| Traceability matrix | Links each requirement to its design, its test and the current status |
| Audit trail | Shows the last 12 actions with their hashes |

## Why it is built this way

- **Old test results do not release a new setup.** Each result carries a fingerprint of the control settings, and other settings make it stale. Limit: the fingerprint covers settings, not the program code.
- **A change with a failed test is refused by the server.** Three of the four sample changes fail a test: higher gain, no door interlock and a wider alarm limit. Limit: the same visitor can request, test and release a change, with no second person.
- **The likely cause comes with its checks.** The page shows which readings matched, so a technician can disagree. Limit: the ranking knows five faults. With the higher-gain change open, it names the damper when the transmitter is at fault.
- **An open door does not cause a false alarm.** The door contact holds back the pressure alarm. Limit: it does so for as long as the door is open. A door left open for 120 seconds raised no alarm in a trial, and the tests only cover 55 to 60 seconds.

![The traceability matrix and audit trail after a refused release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cleanroom-bas-qualification-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Simulated plant and alarms]
  P --> D[Diagnosis rules]
  A --> S[Change control and audit trail]
  S --> Q[Test protocols]
  Q --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, FastAPI, Pydantic, Uvicorn |
| Simulation | `plant.py`: air pressure, temperature and two control loops |
| Data | One state in memory per browser page, no database |
| Page | One HTML file, no build step |
| Tests | pytest and httpx |

## Run it

Needs Python 3.11 or newer. The app opens on port 8080.

```bash
cd projects/cleanroom-bas-qualification-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/uvicorn basdesk.api:app --port 8080
```

## Technical details

- **Time step:** the plant is calculated in steps of 5 seconds. A fault starts after 300 seconds.
- **Alarm delay:** 30 seconds for room pressure and 60 seconds for the others.
- **No model:** the diagnosis compares fixed checks with the last reading.
- **Audit trail:** entries are linked by hashes and the newest 200 are kept in memory. The app has no function that checks the chain.
- **Privacy:** there is no sign-in. Each page load gets its own state, and reloading the page starts again. The server keeps up to 200 of these states.
- **Tests:** a healthy plant, each of the five faults, the protocols, refused changes, stale results, the audit links and the web calls.
- **Not included:** a real BACnet connection, electronic signatures, saved records and undoing a released change. It shows the flow and is not a validated system.
