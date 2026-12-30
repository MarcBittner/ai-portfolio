# Contact center call fault desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contact-center-call-fault-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Calls drop, audio goes one way, callers wait in a queue nobody serves, or tickets open with no name on them.
This desk replays 48 calls for each of four such faults, names the cause from the call records, lets you test a fix
and writes the incident report.

**Live demo: [contact-center-call-fault-desk-demo.tanglement.dev](https://contact-center-call-fault-desk-demo.tanglement.dev)**

All calls, numbers and sites are invented. The replay is a simulation and nothing connects to a phone system.

## Try it

1. **Remote agents cannot hear callers** opens with its cause and the calls that fail.
2. Set **Softphone jitter buffer** to 120 and press **Replay the calls**: the calls still fail.
3. Set the firewall rule to **allowed** and replay: no call fails.
4. Press **Copy report** for the root cause, change record, rollback and escalation path.
5. Under **Check other call records**, press **Fill in an example**, then **Check records**.

## How it works

| Part | What it does |
| --- | --- |
| `src/desk/calls.py` | Builds the call records; the chosen settings decide what happens to each call |
| `src/desk/diagnose.py` | Four rules that read the records only, not the fault or the settings |
| `src/desk/report.py` | Incident report and change record |
| `src/desk/api.py` | FastAPI service, CSV reading and input limits |

Limits: it knows these four patterns and no others, and the records are a short summary of each call, not a SIP or RTP capture.

## Run

```sh
pip install -e '.[dev]'
pytest
uvicorn desk.api:app --port 8080
```
