# Support agent operations desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone has to run the AI agent that answers members by chat, voice and email. This desk
shows how well it does on each channel, whether a change to it may ship, and which dispute
work can be automated with a person still signing off.

All data is invented and approvals are simulated.

![Containment and satisfaction for chat, voice and email](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-ops-desk/docs/main.webp)

## Try it

1. Start it as in Run it. On the first tab, read containment (contacts the agent resolved) and satisfaction for each channel.
2. Open the change gate tab, click a change and press **Run it**. Try all four: one is promoted a step, one is held, and two are rolled back.
3. Under the wrong proposals, press **Try it** on each. Each is rejected with a reason.
4. Open the dispute tab, click the first dispute and press **Run it**, then **Approve (simulated)**. The audit tab lists the decision.
5. Run the other disputes. One asks for evidence, one goes to a person only and one goes to engineering.

## Screens

| Screen | What it does |
|---|---|
| Agent by channel | Containment, satisfaction, the journeys the agent could have resolved but handed off, and a target range |
| Change gate | Checks four replayed changes and lists the next steps |
| Dispute automation | Routes five disputes, shows the legal clock and a table of assumed savings |
| Audit | Lists the latest approvals and rejections |

## How the AI is kept honest

The model is optional. Without it the rules answer alone.

- **Rules own the verdict and the route.** A model reply is compared with the rules' answer and rejected with the reason when they differ. So the model can agree or be turned down, but it cannot change the result.
- **A hard failure rolls a change back.** A missed handoff, satisfaction under 4.2 or tool errors of 1.5% or more means rollback, whatever the containment. A large enough containment drop holds it, as do fewer than 200 replays.
- **Containment counts what the agent should resolve.** Bankruptcy, fraud and hardship contacts are left out of the main figure, and the figure over all contacts is shown beside it.
- **Dispute work that moves money or closes a case waits for a person.** The rules never pick full automation, and a proposal for it is rejected. The approval is a button with no sign-in behind it.

![A change rolled back because two callers never reached a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-agent-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Rules and invented data]
  A -->|optional| M[Model gateway]
  M --> V[Compare with rules]
  R --> V
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, served by Uvicorn |
| Page | One static HTML page |
| Data | 1,800 generated contacts, four agent changes and five disputes, held in memory |
| AI | Optional chat endpoint behind LLM_GATEWAY_URL |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this from the project folder.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
PYTHONPATH=src .venv/bin/uvicorn opsdesk.api:app --port 8080   # http://localhost:8080
```

Run the tests with .venv/bin/pytest -q. Set the LLM_GATEWAY_URL variable to make the button
**Ask the model first** call a model.

## Technical details

- **Privacy:** there is no sign-in, and every visitor shares one audit list. A restart clears it. When a model is used, the caller's address is sent along as a visitor id.
- **Canary steps:** a promoted change moves up one step of 5, 25 and 100 percent.
- **Legal clocks:** 10 days for card disputes and 30 days for bureau disputes, shown as days left.
- **Savings:** the minutes, volumes and cost behind the table are assumed, not measured.
- **API:** GET /api/scorecard, /api/changes, /api/disputes, /api/value and /api/audit, POST /api/run and /api/decide, and POST /api/bad-proposals, with a list at GET /api/bad-proposals/change or /dispute.
- **Not included:** a real agent, real replays, user roles and a stored audit trail.
