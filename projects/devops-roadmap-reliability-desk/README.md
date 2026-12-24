# DevOps Roadmap and Reliability Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://devops-roadmap-reliability-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A manager of three technical teams has more ideas than people for the next three months. This desk
works out how much time is left after emergencies and daily upkeep, picks the projects that fit,
and shows which problems will still be open afterwards.

**Live demo: [devops-roadmap-reliability-desk-demo.tanglement.dev](https://devops-roadmap-reliability-desk-demo.tanglement.dev)**

The teams, projects, incidents and numbers are all invented.

![The capacity figures and the ranked roadmap for a steady quarter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devops-roadmap-reliability-desk/docs/main.webp)

## Try it

1. The page opens on **A steady quarter across the three disciplines**. The team has 11 engineer-quarters. After on-call and upkeep, 7.85 are left for the roadmap, and the plan uses 7.8.
2. Press **A compliance audit lands in the quarter**. The audit project is now required and brings the project it depends on, so others move to "next quarter".
3. Under the delivery path, press **Terraform change: tighten an IAM role used by the session API**. Each step is marked "pass" or "manual". The list below names the projects that would close the manual ones.
4. Press **Draft the operating brief** for a summary written by code. Tick **Use the shared model to word the brief** and press it again to try a model.
5. At the bottom, press **Check this plan** on any of the seven risky plans. Each is rejected with a reason.

## What it does

| Part | What it shows |
|---|---|
| **1. Pick the quarter** | Five situations, the time left for new work, and 18 projects ranked with an outcome and a reason |
| Delivery path | How one of four sample changes would travel from code to production under the plan |
| Reliability desk | On-call cover, alerts, recovery readiness and incidents, today and after the plan |
| **4. Operating brief** | A short summary with its source named below it |
| **5. Plans a hurried manager might approve** | Seven risky plans and the rule each one breaks |

## How the AI is kept honest

- **Code picks the plan, and the model only words the brief.** Required projects come first, then one per team, then the best value for the time. It fills step by step, so a better mix can exist: in the audit quarter another valid plan scores 75.0 on the desk's own scale, against 69.7.
- **A brief with an unknown number is thrown out.** Code compares each figure with the numbers the desk worked out. It does not read the sentence, so a number written as a word, or a right number in the wrong place, gets through.
- **Some promises are blocked by a word list.** "Zero downtime" and "guarantee" are refused. "No downtime and full compliance" passed in a test.
- **The brief works without a model.** If no model replies, is busy or fails the check, you get the text written by code. The source line says which one you are reading.
- **A broken plan is refused with the reason.** Code checks time, order, required projects and all three teams. The page offers seven prepared plans; your own can be checked only through the API.

![A brief with its source line, and a risky plan rejected with a reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/devops-roadmap-reliability-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  D[domain.py: projects and situations] --> E[engine.py: time, plan, plan check]
  A --> E
  E --> O[ops.py: delivery path, on-call, recovery]
  O --> N[narrative.py: brief and its check]
  N -->|brief written by code| M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file, no build step |
| Data | Python constants, no database |
| AI | A chat model behind a gateway, called with the standard library |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer. It works without a model: the source line then reads "offline rules (no model answered)".

```bash
cd projects/devops-roadmap-reliability-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=   # optional: address of a chat gateway
uvicorn devops_desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Time:** new hires count half. On-call takes 15% of the team, and double in the rough quarter. A reserve for upkeep comes off too.
- **Build, buy or leave:** a project for one team that gives no edge goes back to that team. One that costs much less to buy is bought.
- **After the plan:** the effects are fixed assumptions in code, such as a restore drill that meets the recovery targets. They are not forecasts from real data.
- **What stays open:** an overdue task and tasks without an owner still count as gaps after the plan, because a budget does not assign a person.
- **Privacy:** no sign-in, and the server keeps no state between requests. A brief sends the text and the visitor's network address to the gateway, if one is set.
- **Tests:** they cover the time sums, the plan rules in all five situations, the seven risky plans, recovery, the delivery path and the brief check.
- **Not included:** links to real monitoring, ticketing or release tools, and editing the projects in the page.
