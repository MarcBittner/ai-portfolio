# Access Decision Trace

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://access-decision-trace-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team at a broadband provider keeps hearing "why can't I get in?", and has to
tighten access without stopping field crews from working. This app shows why a staff sign-in
was allowed or denied, what a strict software allow list would stop before it is switched on,
and which sign-ins look like an attack.

**Live demo: [access-decision-trace-demo.tanglement.dev](https://access-decision-trace-demo.tanglement.dev)**

The company, people, devices and events are invented.

![The trace of one denied sign-in](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/access-decision-trace/docs/main.webp)

## Try it

1. The page opens on **luis.ortega**, who is denied the field service tickets because an endpoint sensor is degraded. Press **Simulate fix** and the decision turns to **ALLOW**.
2. Press **Trace** on the **noor.haddad** row. Two checks failed. Press the first **Simulate fix** (group membership) and the decision becomes **STEP UP**, because the network console needs a stronger sign-in than a text message code.
3. Open **Application control rollout** and press **Switch ring to Block**. It is refused, and the message names the fiber splice tool and the provisioning script.
4. Press "Allow publisher" on a splice tool row, then "Allow file hash" on the script. The screen reads **Ready to block**. Press **Switch ring to Block** again to see the policy.
5. Open **Detections**. Three are found. On the card for **sam.webb**, press **Open the sign-in trace** to see the checks behind that sign-in.

## Screens

| Screen | What it does |
|---|---|
| Sign-in trace | This morning's sign-ins, each with its checks, the decision and an audit record. A failed check shows the fix and its owner |
| Application control rollout | The programs seen in a rollout ring, and what Block mode would do to each |
| Detections | Detections over sign-in and device events, with their rules in YARA-L |

A rollout ring is a group of computers that gets a change together. The rings here add up:
IT and engineering first, then field crews, then customer support.

## Why it is built this way

- **One failed check does not stop the others.** There are nine checks on identity, device and endpoint. The app's tier decides which apply, and the rest show "Not required". A help desk can then see the failures together. The limit: the checks read invented records, not a live identity or endpoint product.
- **The worst result wins.** A sign-in with a step up and a deny is denied. The limit: a simulated fix only marks a check as fixed for that request. It repairs nothing.
- **Block mode is refused while known work would stop.** The server answers with the program names. The limit: a program counts as work unless it is on a list of three unwanted ones. The "file hash" rule the page offers for an unsigned program is only its file name. No hash is computed.
- **A detection can open its sign-in.** Three rules look for a success after repeated denied pushes, a sign-in from a host with a fresh high detection, and one from a host whose sensor reported degraded in the hour before. The limit: a button appears only when a sign-in record matches the user, host and time, so one of the three cards has none.

![The application control rollout screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/access-decision-trace/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[policy.py: sign-in checks]
  A --> C[appcontrol.py: rollout preview]
  A --> T[detections.py: three rules]
  P --> D[data.py: invented fleet and events]
  C --> D
  T --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Page | One HTML file with a plain script and stylesheet |
| Storage | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
pip install -e ".[dev]"
pytest
uvicorn accesstrace.api:app --port 8080
```

Then open http://localhost:8080. The API description is at `/docs`.

## Technical details

- **State:** the server keeps none. Simulated fixes and allow rules travel with the requests that use them, so visitors do not affect each other. Reloading the page clears them.
- **Data:** six sign-ins, six devices and four apps, written by hand in `data.py`. No language model is used.
- **Limits:** the Python rules run on the sample events. Events are then shown with Google SecOps UDM field names. The YARA-L text is shown, not run, and nothing is sent to Google SecOps. The policy output is this app's own format, not a vendor's API format.
- **Tests:** they cover the sign-in decisions, step up beside deny, the refusal of Block mode, the three detections and a near miss with four denied pushes.
- **Not included:** live Okta, CrowdStrike or Google SecOps connections, and sign-in to the demo itself.
