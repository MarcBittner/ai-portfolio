# Support Floor Copilot

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-floor-copilot-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

When too many customers write or call at once, someone has to decide who helps where. This desk
watches three queues on a support floor, spots a long wait before it happens, and proposes who
should move. You approve the move, or let the agent make it within limits.

**Live demo: [support-floor-copilot-demo.tanglement.ai](https://support-floor-copilot-demo.tanglement.ai)**

The floor, the people, the customers and the numbers are all invented.

![A chat surge, the limits set for the agent and the three queues](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-floor-copilot/docs/main.webp)

## Try it

1. Keep **Chat surge after a product email** selected. The clock reads 10:00. Under **Waiting for you** the agent proposes to move Ravi from Email to Chat. That cuts the worst chat wait from 33.7 to 15.0 minutes.
2. Press **Back 15 min**. At 09:45 the agent saw one odd interval and held back: "unconfirmed, held for one more interval".
3. Press **Forward 15 min**, then **Approve** on the move. Step on to 11:00. The minutes above target stand at 56, against 109 with no agent.
4. Pick **The chat feed goes quiet while chat is surging**. The chat numbers are 45 minutes old, so the agent says it is not acting on that queue.
5. Return to the first situation, set **Moving agents between queues** to **Auto** and step forward. The move now happens without you, and **Audit trail** names the agent.

## What it does

| Part | What it shows |
|---|---|
| Situations | Three scripted shifts: a chat surge, two people calling in sick, and a silent chat feed |
| Limits | Moves can be off, ask or automatic. Extra time can be off or ask |
| Queues | Volume against forecast, staff and waiting time for chat, email and phone |
| **Waiting for you** | Each proposal with what the agent saw, why, and who it passed over |
| **Audit trail** | Moves, refusals and unanswered requests, with who decided |
| **Safety checks** | Nine checks run on the three situations |

## Why it is built this way

- **Rules decide, and no language model is involved.** The agent projects the next four intervals from live volume, forecast and staff, so the same input gives the same answer. The forecast is a fixed curve and does not learn.
- **Old or odd numbers stop it.** It does not act for a queue whose feed is two intervals late, or on one sudden jump until it repeats. The guard covers the queue in need. A silent queue can still lend an agent, judged on its forecast.
- **The customer's rules bind the agent.** A proposal on its own does not take someone off phones if fewer than three would stay, but approving two proposals of one interval can go below three. The agent grants extra time twice a day at most and leaves a moved person alone for two hours. Sickness can still push phones below three.
- **Spending needs a person.** Moves may run on their own if the lending queue stays under half its waiting target. Extra time has no automatic setting, in the page or in the API. There is no sign-in, so whoever has the page open is that person.

![The audit trail after the agent moved someone on its own](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-floor-copilot/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|situation, time, limits, answers| A[FastAPI]
  A --> G[agent.py: replay the shift]
  D[data.py: queues, policy, situations] --> G
  G --> O[Check the feed]
  O --> P[Project four intervals]
  P --> F[Propose, act or hold]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file, no build step |
| Data | Python constants, no database |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/support-floor-copilot
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn support_floor_copilot.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Time:** a shift runs in intervals of 15 minutes from 08:00. For each request the server replays it from the start with your answers, and stores none of them.
- **Reload:** your answers live in the page, so a reload loses them.
- **No answer:** a request you leave open expires at the next interval. The first one is logged, and repeats right after it are not.
- **Targets:** 4 minutes for chat, 30 for email and 2 for phone.
- **Automatic moves:** at most two at a time for one queue. If the lending queue would get too busy, the agent asks instead.
- **Results in the demo:** over a full shift on automatic, with extra time left unanswered, the minutes above target fall from 400 to 96 in the chat surge. The situations were written for this demo, so this says little about a real floor.
- **Privacy:** no sign-in, no customer messages and no real names.
- **Tests:** they cover the held interval, the stale feed, the three move settings, the phone minimum, expired requests and refused input.
- **Not included:** live phone or chat systems, real rosters, breaks and skills beyond the three queues.
