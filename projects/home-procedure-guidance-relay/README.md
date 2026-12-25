# Home Procedure Guidance Relay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://home-procedure-guidance-relay.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A patient does an injection at home while a clinician guides them from somewhere else.
This app passes messages between them, checks who may say what, and keeps a log that shows edits.

**Live demo: [home-procedure-guidance-relay.demo.tanglement.ai](https://home-procedure-guidance-relay.demo.tanglement.ai)**

The procedure and readings are invented, and there is no patient data. It is a demo, not a medical device.

![A clinician console and a patient headset side by side with the event stream](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-procedure-guidance-relay/docs/main.webp)

## Try it

1. Press **Run the guided scenario**. Six steps go by, one reading shows an alert for an angle of 72, and the headset's attempt to send guidance is refused.
2. Press **Verify log**. The result says the chain is intact.
3. Press **Tamper with event 3**, then **Verify log** again. The result says the chain is broken at event 3.
4. Press **Replay from log**. It rebuilds the last step, the guidance and reading counts and the refusals from the stored events.
5. Press **Send guidance** or **Send telemetry (angle 72)** to send messages of your own.

## What it does

| Part of the page | What it does |
|---|---|
| Clinician console | Lists the steps, sends a line of guidance and shows alerts |
| Patient headset | Shows the current step or guidance, and sends readings |
| Result | Shows the answer of the check, the tamper button or the replay |

The server is the part between the devices. No real headset or phone is attached: the page plays both sides.

## Why it is built this way

- **A connection needs a signed token.** The token names the session, role and device and lasts 15 minutes. On connecting, an expired token or one for another session is closed with code 4401. The limit: the demo hands a token for any role to whoever has the session id.
- **The role decides the message type.** A clinician may send steps, guidance and an end message; a headset or phone may send readings and acknowledgements. A headset that sends guidance gets a refusal, and the refusal is logged. The limit: not every malformed message is refused or logged.
- **The log shows edits.** Each row's hash covers the row before it, so the tamper button's edit, or a deleted middle row, is reported. The limit: someone who recomputes the hashes, or removes the newest rows, is not noticed.

![The chain reported broken at event 3 after the tamper button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-procedure-guidance-relay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Clinician console] <-->|WebSocket| S[FastAPI relay]
  H[Headset] <-->|WebSocket| S
  S --> P[Token and role checks]
  P --> L[(Hash chained log in SQLite)]
  L --> R[Verify and replay]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI with WebSockets, Uvicorn, pydantic |
| Data | SQLite, held in memory unless a path is set |
| Signing | HMAC tokens and chained log hashes from the standard library |
| Screen | One HTML page with its own script, no framework |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
export RELAY_SECRET=change-me-to-a-long-random-text
./run.sh setup
.venv/bin/pytest -q -k "not websocket"
./run.sh serve
```

Then open http://127.0.0.1:8079. That filter leaves out the tests with websocket in their name, one of which hung here.

## Technical details

- **Secret:** set `RELAY_SECRET`. Without it the server signs with a default that is written in the public code.
- **Storage:** `RELAY_DB` takes a SQLite path. The list of open sessions stays in memory, so a restart forgets it.
- **Privacy:** there is no sign-in. The demo tamper route lets whoever has a session id rewrite one of its rows, to show detection.
- **Limits:** one process holds the sockets. A process accepts 200 sessions and does not free them. The guidance text is at most 280 characters.
- **Tests:** they cover token failures, role and range rules, edit and gap detection, and the two-socket relay.
- **Not included:** video, real hardware, shared messaging between several copies.
