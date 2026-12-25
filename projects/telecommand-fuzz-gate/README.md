# Telecommand fuzzing gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://telecommand-fuzz-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A flaw in the software that reads a spacecraft's commands can let an outsider in. This app
attacks each release of a simulated command reader, keeps a short recipe for each kind of crash it finds,
and blocks the release while a crash it knows of still happens.

**Live demo: [telecommand-fuzz-gate.demo.tanglement.ai](https://telecommand-fuzz-gate.demo.tanglement.ai)**

The spacecraft is invented and its defects are planted on purpose. Nothing here talks to
real hardware or radios.

![Release 1.0 blocked, with the list of crashes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/telecommand-fuzz-gate/docs/main.webp)

## Try it

1. Open the page. Release 1.0 shows BLOCK. On the first crash press **Replay it**, then **Approve and file ticket**.
2. Read the attack paths from a bare radio to flight software memory.
3. Press "Release 1.2". An old attitude mode crash is back, so it is blocked. Press "Release 1.3" and it passes.
4. Go back to "Release 1.0". Press **Ask the model to plan**, then **Try a bad plan**.
5. Press **Run the evaluation**.

## What it does

| Part | What it does |
|---|---|
| Run the release gate | Picks a release, fuzzes it and replays earlier crash recipes |
| Crashes, each one reproducible | Severity, access needed, fix and a replay command |
| Attack paths across the boundary | Ground-key defects stacked on the authentication bypass |
| Agent-driven test planning | A model picks fields to mutate, and code measures the plan |
| Does it actually find things? | Planted defects found, false alarms and a random-bytes comparison |

## How the AI is kept honest

- **Code decides what counts as a crash.** The fault conditions are written in the simulated parser, and the model has no part in them. Limit: a flaw nobody wrote a condition for goes unnoticed.
- **The gate never uses the model's plan.** While a release has defects, the page measures a plan against uniform mutation, but the gate fuzzes without one. Limit: so the model changes what you read, not the verdict.
- **The same release gives the same crashes.** The gate's fuzzer starts from a fixed seed and a fixed budget of 6000 test cases. Limit: change the code or the budget and the findings can change.

![A rejected plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/telecommand-fuzz-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Gate]
  G --> F[Fuzzer]
  F --> T[Simulated parser, four releases]
  A --> P[Planner]
  P -->|chat request| M[Model endpoint, optional]
  P --> F
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| Fuzzer | Own code in `fuzzer.py`: format-aware mutation guided by branches reached |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/telecommand-fuzz-gate
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m tcfuzz.evaluate
./run.sh    # http://127.0.0.1:8080
```

The evaluation exits with an error if a planted defect is missed, a release without it is flagged, or a recipe does not replay.

## Technical details

- **Frame:** sync bytes, flags, application id, sequence number, length, body, a short authentication tag and a CRC-16.
- **Planted defects:** trusted length field, unchecked mode index, table write overflow, a maintenance flag that skips authentication, replayed sequence numbers and uncapped segment reassembly.
- **Regressions:** recipes come from fuzzing the earlier releases in the same process. They are not kept on disk.
- **Tickets:** kept in memory. The page sends a fixed approver name and there is no login. The server files a ticket only for a crash found on that release.
- **Privacy:** the planner sends the release number and note, its fixed instructions, and a visitor id taken from a forwarding header or the caller's address. The request has no key and no model name. A reply with no text can fail the request.
- **Not included:** a real radio, a real flight software target, sanitizers or emulators. Tactic labels borrow SPARTA tactic names and are not a technique mapping.
