# Support Agent Operating Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-containment-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI support agent answers members on chat, voice and email, and one person has to answer
for what it does. This desk helps that person choose what the agent takes on next, test a
change before members get it, and move dispute work into steps that stop for a person.

**Live demo: [agent-containment-release-desk-demo.tanglement.dev](https://agent-containment-release-desk-demo.tanglement.dev)**

All conversations, changes and dispute cases are invented.

![Results by channel and the reasons members are handed to a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-containment-release-desk/docs/main.webp)

## Try it

1. On **1 · The agent**, compare chat, voice and email. In the journey table, click **Change payment due date** to read conversations that were handed to a person.
2. On **2 · Changes and rollback**, click **Approve fee reversals up to $25 without a person**. It is blocked because money would move without a person. Click **Never hand off when the member asks for a person**. It is blocked because voice satisfaction falls under 4.0.
3. Click **Ask for the dispute reason before handing off**. Tick **inject a regression at 25% of traffic** and press **Release in stages (5% → 25% → 100%)**. It rolls back at 25% and shows the rules that tripped.
4. On **3 · Automating disputes**, click case **CD-201**. The workflow lists the evidence, proposes an action and waits. Press **Approve as a person** and the audit list appears.

## Screens

| Screen | What it does |
|---|---|
| 1 · The agent | Share of contacts the agent closes and member satisfaction by channel, handoff reasons, and a ranked list of journeys |
| 2 · Changes and rollback | Replays a proposed change over the contact log, then releases it in stages |
| 3 · Automating disputes | A table of manual processes, eight runnable dispute cases, and modelled savings |

A journey is one kind of request, such as a lost card.

## Why it is built this way

- **A change that fails a check is not released.** The checks are overall share closed by the agent (a fall of more than one point fails), satisfaction on each channel (an average, rounded to two decimals, under 4.0 fails) and money moved or accounts closed without a person. The page shows no release button, and the server answers with an error. The limit: the third check counts conversations that the change's own rule marks, so it would not detect a new kind of risky change by itself.
- **A staged release can roll back.** It steps through 5%, 25% and 100% and stops when satisfaction is under 4.0 or the share closed drops more than three points. The limit: there is no real traffic. Each stage reuses the replay's figures, so only the injected regression trips the rules.
- **The dispute workflow stops at a person.** It classifies the case and proposes an action, and the server refuses a decision until the case has been run. The limit: approving only marks a line in the audit list. Nothing is sent, closed or paid, and there is no sign-in to show who approved.
- **A target is a range with its assumption.** The range runs from today's share to today's share plus 60% of the handoffs that policy does not require, both rounded to whole percents. Journeys that always need a person show "intake only". The limit: the 60% is an assumption written into the code, not a measurement.

![A change replayed and rolled back during a staged release](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-containment-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[data.py: seeded contact log] --> M[metrics.py: rates and ranking]
  D --> G[gate.py: replay, release, rollback]
  A --> M
  A --> G
  A --> W[workflows.py: dispute cases and audit list]
  W -.optional.-> L[llm.py: model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with a plain script |
| Storage | None, state is held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
pip install -e ".[dev]"
pytest
uvicorn ops_desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Data:** 600 conversations built from a fixed seed. Satisfaction, costs and monthly volumes are invented. Ranges on the channel cards are 90% intervals.
- **State:** the live version, release log and audit list are shared by everyone using the same server. `POST /api/reset` clears them, and so does a restart.
- **Model:** the page does not ask for one. An API call to run a case with `use_llm` set, on a server with `LLM_GATEWAY_URL`, sends the case summary to that endpoint to be reworded. The request carries no key and no model name. It does carry an address header taken from the request, which a caller can set.
- **Model reply check:** a reply must name the case or its category and avoid "approved", "refunded", "credited" and two phrases about closing. This is a word check: "credit issued" passes. A reply in an unexpected shape can make the request fail.
- **Tests:** they cover the gate verdicts, release and rollback, the wait for a person, the reply check and the process table order.
- **Not included:** a real agent run, real traffic, sign-in and saved state.
