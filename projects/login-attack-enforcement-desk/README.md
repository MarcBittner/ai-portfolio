# Stop stolen-password logins without locking out real players

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://login-attack-enforcement-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Thieves are trying leaked passwords on a game site's player accounts, and the defences
only watch. This app lets a security team switch them on step by step, see the cost to
real players, and work the related bug reports.

**Live demo: [login-attack-enforcement-desk.demo.tanglement.ai](https://login-attack-enforcement-desk.demo.tanglement.ai)**

The players, the traffic and the bug reports are invented.

![The attack desk with every rule still only watching](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/login-attack-enforcement-desk/docs/main.webp)

## Try it

1. Press **Reset demo**. On **Active attack**, in the row "One client trying many accounts", press **challenge**, then **block**. Accounts taken over falls from 62 to 40.
2. In the row "Mobile request without app attestation", press **challenge**, then **block**. Takeovers fall to 0, 43 real players get an extra step, and the block is refused.
3. Press **Draft incident note** for a short update in plain words.
4. Open **Bounty and fix deadlines**. In BB-211's list pick critical and press **Confirm**. A deadline date appears, 2 days after the report date.
5. Press **Retest passed** on BB-198 to close and pay it. Press **Apply the fix** and the merge check passes.

## Screens

| Screen | What it does |
|---|---|
| Active attack | Takeover counts, a minute by minute chart, five rules with three modes, the two sign-in routes and the incident note |
| Bounty and fix deadlines | Findings with owner, severity and deadline, and a check of sample route code |

## How the AI is kept honest

- **The note's digits are checked against the replay.** The limit: commas and leading zeros are ignored, so "6,2" passes as 62, and two figures swapped, a wrong unit or a wrong sentence in words also get through.
- **A rule moves one step at a time.** Watching cannot jump to blocking. The limit: going back to a looser mode is always allowed.
- **Blocking is refused above 0.5% of real sign-ins.** Each rule is measured on its own over the hour. The limit: the harm of several blocking rules together is not added up, and challenge has no limit.
- **A finding closes only when a retest is marked passed.** Shipping a fix moves it to retest. The limit: the retest is a button, and nothing is tested.

![A refused block, with the number of real players it would hit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/login-attack-enforcement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[FastAPI app]
  T[Invented hour of sign-ins] --> R[Rules and replay]
  R --> A
  A --> B[Finding workflow]
  A --> C[Route check on sample code]
  A --> N[Incident note]
  N -.->|optional| G[Model gateway]
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | React 18, TypeScript, Vite |
| Route check | Python's `ast` module |

## Run it

You need Python 3.11 or newer and Node.js with npm.

```bash
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm run build && npm test && cd ..
python -m loginwatch    # http://127.0.0.1:8080
```

For a model-written note, set `LLM_GATEWAY_URL` to a chat gateway that takes requests with no model name or key.

## Technical details

- **Simulation:** one hour of traffic is generated from a fixed seed. Each rule is evaluated in time order. A challenge is assumed to stop every script and to be passed by each real player, so real results would be worse.
- **Attack labels:** the app knows which sign-ins are attacks because it made them. A real service would not.
- **Route check:** it reads three sample files held in the app and looks for a `bot_check` decorator on functions that take `Credentials`. It does not read this project's own routes or run in any pipeline.
- **Deadlines:** 2 days for critical, 7 for high, 30 for medium and 90 for low, against a fixed date.
- **Privacy:** there is no sign-in. Modes, findings, the route-check fix and the audit list are shared by each visitor of one server, and anyone can reset them. With a gateway set, the five figures and the visitor's address header are sent to it.
- **Storage:** state is in memory and a restart clears it.
- **Tests:** `pytest -q` covers the rules, the block refusal, the finding workflow, the route check, the note check and the API; the Vitest run covers the screen helpers.
- **Not included:** a real traffic feed, or changes to any real defence.
