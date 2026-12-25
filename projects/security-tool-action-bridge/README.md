# Security Tool Action Bridge

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-tool-action-bridge-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security engineer lets an AI agent act on the company's security tools. The agent says
"isolate this laptop", but each tool knows the laptop by another name, and a reused name can
cut the wrong person off. This demo finds the machine the agent means, sends the tool its own
request, and checks the result before it says "isolated".

**Live demo: [security-tool-action-bridge-demo.tanglement.dev](https://security-tool-action-bridge-demo.tanglement.dev)**

The tools, machines and alerts are invented.

![Two laptops share one name, and the bridge has refused to send the call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-tool-action-bridge/docs/screenshot.png)

## Try it

1. Press **Run call**. The call for `LT-FIN-014` is refused, because two laptops carry that name. The page shows that taking the match seen last would isolate the Payroll laptop.
2. Press **Let the agent pick again**. The target becomes the Accounts payable laptop, because it held the alert's network address at the time of the alert. **Target decided by** says whether a model or a rule chose.
3. Leave **Harrier EDR will** on `act, then time out` and press **Run call**. The screen says the host may or may not be isolated.
4. Press **Read back**. The bridge finds its first request at the console, sends nothing twice, and shows "Isolated".
5. Open `DC-01` and press **Run call**. It is a domain controller, so the call waits for **Approve this call**. Approve it and run it. This console says OK before the host has applied the change. **Read back** confirms it.

## What it does

| Part | What it does |
|---|---|
| Calls from the agent | Four alerts, each with one thing that makes the agent's call unsafe to send as it is |
| Machines that match | The machines the call could mean, with address leases and last contact |
| Requests to the consoles | The requests sent for this call, with their answers |
| Why these records belong together | Each console's own field names, and which values joined the records |
| What each agent function means per console | Request, first answer and proof for isolate and release |

## Why it is built this way

- **A shared hostname does not join two records.** People reuse names. Records join on serial, machine GUID or MAC address. A GUID or MAC seen on two serials is ignored, because cloned disks and shared docking stations copy them. The limit: a record that has only a hostname stays on its own.
- **The model proposes and code decides.** The model must name the fact that settles the target. Code accepts only an address lease of that machine that covers the alert time. The limit: other kinds of evidence go to a person, who can still pick the wrong machine after a warning.
- **A timeout means unknown.** In this EDR a second request opens a second job, and one release then leaves the host cut off. So the bridge looks for its own reference first and sends again only if the first request is not there. The limit: a request that arrives after that check would still open a second job.
- **"OK" is not proof.** Each console has its own check for "in force", and the bridge reads it before it says "Isolated". The limit: it trusts what the console reports and does not test the host's network.

![After a timeout, the read-back finds the first request and confirms the laptop is isolated](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-tool-action-bridge/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  R[Records from EDR, XDR, MDM, identity, cloud, DHCP] --> M[One data model] --> J[Join on strong keys]
  A[Agent call] --> E[Engine: target, approval, send, read back]
  J --> E
  E -->|candidates as facts| L[Model or rule]
  L -->|device and fact| E
  E --> D[Adapter per console] --> C[Simulated consoles]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file, no front-end build |
| Model | Optional, through an OpenAI-compatible address |
| Tests | pytest, Ruff |

## Run it

Needs Docker, or Python 3.11 or later for the tests.

```bash
docker build -t security-tool-action-bridge .
docker run --rm -p 8080:8080 security-tool-action-bridge
```

Then open http://localhost:8080. The tests:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Data model:** `records.py` maps six record formats to the same fields. `resolve.py` joins them into machines and flags a group that carries two serials.
- **Functions:** `adapters.py` holds the request, the read-back and the proof for each function and console. A third console needs an entry there, its field names in `records.py` and a client in `engine.py`.
- **Model:** set `LLM_GATEWAY_URL` to the address before `/v1/chat/completions`, and `LLM_MODEL` if it needs a name. No key is sent. After 8 seconds without an answer, or without a gateway, the rule in code decides and the page says so.
- **Simulation:** the consoles run inside the app. They take a method, path and body and keep their own state. The timeout is simulated too.
- **Visitors:** each browser tab has its own sample data in memory. The app keeps the 200 most recent, and a restart clears them.
- **Not included:** real vendor connections, sign-in, stored history, and an agent that writes its own calls. The four calls are fixed.
