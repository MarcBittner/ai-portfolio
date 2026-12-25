# Which of this quarter's promises will be missed, and why

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mail-product-commitment-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The head of engineering for a small mail product has to promise a quarter of work across
five teams. This app shows which promises will miss, why, who owns each one and which AI
feature is not ready, then writes the update for leadership.

**Live demo: [mail-product-commitment-planner.demo.tanglement.ai](https://mail-product-commitment-planner.demo.tanglement.ai)**

The teams, people and work are invented.

![The quarter plan with late commitments and the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mail-product-commitment-planner/docs/main.webp)

## Try it

1. Press **Reset sample data**. The counts read 2 late, 2 missing an owner or support and 1 AI feature not ready.
2. In the row **Single sign-on for enterprise customers**, press **Move up**. Sign-on and the policy controls turn on time, and the hosted storage move and the push notifications turn late.
3. Set **Support owner** on the sign-on row to **Olu**, and **Owner** on the push notifications row to **Wren**.
4. On the message summaries row, tick **Cost per month estimated**. The last two counts drop to 0.
5. Press **Write leadership update**. It reads 8 of 10 commitments on time and lists the two risks.

## What it does

| Part of the page | What it does |
|---|---|
| Counts at the top | Late, blocked, missing an owner or support, AI not ready to ship |
| Commitments | Due and finish week, status with its reason, owners, AI checks, reorder or move to next quarter |
| Team capacity | Engineers, share of time for unplanned work, person-weeks planned and available |
| Leadership update | A short text of risks, doubtful assumptions and moved work |

## Why it is built this way

- **Finish weeks come from written rules.** Each team works its list in order, and an item starts after the work it needs that is still in the quarter. The limit: a team does one item at a time with everyone on it, and holidays are not counted.
- **A late item carries a reason.** If it waited for other work, the one that finished last is named. If not, its team is. The limit: an item too big on its own gets the team reason too, and one cause is given even when both played a part.
- **A hopeful plan is called out.** A team that plans more than 2 points less unplanned work than last quarter is listed in the update. The limit: a smaller drop passes.
- **An AI feature in this quarter is flagged while a box is unticked.** The boxes are privacy, security, cost and human review. The limit: nothing checks that the work behind a tick was done.

![The same plan after sign-on moves up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mail-product-commitment-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page holds the plan] -->|send plan| A[FastAPI app]
  A --> E[Scheduling rules]
  E -->|statuses and update text| P
  D[Invented sample quarter] --> A
```

## Stack

| Layer | Used |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Storage | None |

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn planner.api:app    # http://127.0.0.1:8000
```

## Technical details

- **Schedule:** a team delivers its engineers, times the share not kept for unplanned work, in person-weeks each week. The quarter has 13 weeks.
- **Blocked:** an item still in the quarter is blocked when something it needs has moved to next quarter, or when the team lists cannot be worked in order, for example because items wait on each other.
- **Support owner:** partner promises and paid services need one.
- **Privacy:** there is no sign-in. The plan stays in your browser and is sent to the server to be worked out. Reloading the page brings the sample back.
- **Limits of the input:** up to 20 teams and 100 items.
- **Tests:** `pytest -q` covers the sample result, moving sign-on up, moved and circular dependencies, the unplanned work warning and the routes.
- **Not included:** saving a plan, part-time assignment of people or a language model.
