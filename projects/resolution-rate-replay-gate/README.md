# Resolution rate replay gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://resolution-rate-replay-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer sets up an AI support agent for a client and has to raise its resolution rate. Counting closed tickets is not enough: a ticket closed with the wrong refund also counts as closed. This demo replays past tickets against the agent, shows why each wrong one went wrong, and lets a change go live only when it passes a check.

**Live demo: [resolution-rate-replay-gate-demo.tanglement.dev](https://resolution-rate-replay-gate-demo.tanglement.dev)**

All tickets, orders and amounts are invented.

![The live agent closes 47% of tickets, but only 27% correctly](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resolution-rate-replay-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The live agent closes 47% of tickets, but only 27% correctly, and sends $72.97 wrongly. Press **T-101**: the refund call timed out, the agent tried again, and the customer was paid twice.
2. Press **Try the shortcut: approve every refund**. It now closes 80% of tickets, above the 70% target. Only 47% are closed correctly, and $174.96 is sent wrongly.
3. Press **Go live**. It is refused. The reasons name the money, the rate and two tickets that worked before, **T-110** and **T-111**.
4. Press **Fix the four causes**. The agent closes 73% of tickets, all of them correctly, and sends $0.00 wrongly. Press **Go live**: version 2 is live.
5. Press **T-101** again. Both attempts now carry the same request key, so there is one refund. Press **Draft customer reply**. A line under the reply says whether a model or a fixed rule wrote it.

## What it does

| Part of the page | What it shows |
|---|---|
| Change the agent | Five settings an engineer can switch, with buttons for the shortcut and for the four fixes |
| Replayed tickets | Each past ticket, the right outcome, what the agent did, and what a change fixed or broke |
| Draft customer reply | A reply for a ticket the agent got right, and who wrote it |

## Why it is built this way

- **A closed ticket counts only if it matches the agreed outcome.** Each ticket carries the outcome and amount the support lead agreed on. The limit: 15 tickets are far too few for a real decision.
- **The server replays the tickets again before a change goes live.** It does not trust the numbers on the screen, and it refuses if the live version changed in the meantime. The refund system is a stand-in, so a replay sends no real money.
- **A change is refused if it breaks a ticket the live version gets right.** Fixing one cause must not bring back another. The gate sees only the tickets in the set.
- **Code checks what a model writes.** A reply with a number that is not in the facts, or a refund claim the rules do not recognise as honest, is replaced by a fixed reply. The limit: these are word rules, so a promise in unusual words can pass.

![The repaired ticket: a timeout, a retry with the same key, one refund](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/resolution-rate-replay-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|settings| A[FastAPI app]
  A --> G[Gate: replay and compare]
  G --> W[Agent workflow]
  W --> S[Stand-in order and refund systems]
  A --> R[Reply check]
  R -->|optional| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | HTML, CSS and JavaScript without a build step |
| Data | Python objects in memory, no database |
| Tests | pytest |

## Run it

```bash
docker build -t resolution-rate-replay-gate .
docker run -p 8080:8080 resolution-rate-replay-gate
```

Then open port 8080 on your machine. To run the tests with Python 3.11 or later:

```bash
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **The agent is rule-based here.** It sorts tickets with fixed keyword rules, so two replays give the same result. A language model takes no part in the replay.
- **The parts:** `agent.py` is the workflow, `systems.py` stands in for the client's order and refund systems, with timeouts and a second order format. `gate.py` replays and judges.
- **The model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, with `LLM_MODEL` and `LLM_API_KEY` if it needs them. It only words the customer reply. Without it, or when it fails, a fixed reply is shown.
- **The tests cover** the double refund and its fix, a refund system that stays down, the gate, the reply check, and a publish from an outdated page.
- **Shared state:** visitors share one live version. **Reset sample data** or a restart brings back version 1.
- **Not included:** sign-in, a real help desk or payment connection, and more than one client.
