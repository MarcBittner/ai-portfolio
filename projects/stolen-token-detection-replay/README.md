# Catch a stolen session token

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stolen-token-detection-replay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A thief who copies a sign-in token can act as its owner, without a password. This app
replays a set of made-up logs, raises alerts, blocks noise filters that would hide the thief, and
waits for an analyst before it cuts the token off.

**Live demo: [stolen-token-detection-replay.demo.tanglement.ai](https://stolen-token-detection-replay.demo.tanglement.ai)**

All users, networks, keys and events are invented.

![The replayed day with its alerts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-token-detection-replay/docs/main.webp)

## Try it

1. Open the page. The day is already replayed: 5 of 5 attack events are caught, with 5 false alerts.
2. Press **Ignore sessions that passed MFA**. It says BLOCKED, because the attack events would stop alerting. Then press **Only alert on hosting providers**. It is blocked too, because the second thief used a rented proxy.
3. Press **Ignore the company VPN when the device is managed**, then **Merge**. Do the same with **Ignore mobile carriers when the device is managed**. False alerts drop to 0.
4. Press the session button for dana.kim. A triage note appears with its checks. Press **Attacker: use the token again** (HTTP 200), then **Approve and revoke (simulated)**, then the attacker button once more (HTTP 401).
5. Tick **Cloud audit logs stop arriving**. A blind spot is named, and only 3 of 5 attack events are caught.

## What it does

| Part | What it does |
|---|---|
| Replay the day | Runs the detections over the events and lists the alerts beside the answer key |
| Cut the noise | Tests a proposed filter and shows each check before you can merge it |
| Triage a session | Writes a note on one session and checks it |
| Detections | Shows each rule's code and tests, what it covers and what it misses |
| Evaluation | Runs the rule tests, the filter decisions and the session verdicts against expected answers |

## How the AI is kept honest

- **Code checks the model's note before it is shown as accepted.** The verdict must match the one code worked out, the cited event ids must belong to the session, and for a stolen session the actions must be exactly the needed set. The limit: the summary text is not checked, so it can be wrong.
- **A filter has to pass three checks to merge.** The rule tests pass, no attack event stops alerting, and false alerts go down. The server runs the checks again before it adds a new filter. The limit: they only know the events and tests in this project.
- **The revoke waits for a separate request.** Triage proposes actions; the revoke call, sent by the approve button, records them. A session whose events show only a managed device is refused. The limit: there is no sign-in, so whoever uses the page is the analyst.
- **A missing log is named.** With the cloud log off, the page says which rule can no longer fire. The limit: the page only offers this switch for the cloud log.

![A triaged session with its checks and proposed response](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stolen-token-detection-replay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  T[Synthetic events] --> E[Engine: replay and merge gate]
  D[Detection files] --> E
  A --> E
  A --> R[Triage and note checks]
  R --> E
  R -.->|if configured| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline script |
| Detections | One Python file per rule, with its test events |
| AI | A model behind the address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Without `LLM_GATEWAY_URL` the triage note is rule-based and says so.

```bash
cd projects/stolen-token-detection-replay
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn tokenreplay.api:app --app-dir src --port 8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Privacy:** the model is sent each event's id, time, log, action, networks, device flag and target, plus the allowed actions. User names and the answer key are left out. An address from the `X-Forwarded-For` header, or else the caller's own, goes to the gateway in an `x-visitor-id` header.
- **Model call:** the request carries no API key and no model name, so the gateway has to supply both. `LLM_TIMEOUT` sets its network timeout in seconds (default 60).
- **Verdict:** code calls a session stolen when it changed network on an unmanaged device. A thief on a managed device would be called benign.
- **Filters:** the filters on offer are a fixed list in `engine.py`. The model does not propose or write them.
- **State:** merged filters, revoked sessions and the audit list are kept in memory for the last 500 visitors. A reload starts over.
- **Data:** 13 events across identity, cloud and build logs, and three detections. The revoke is simulated.
- **Tests:** they cover the rules, the merge gate, the missing log, the revoke and a rejected model note.
- **Not included:** reading real logs, and sending alerts anywhere.
