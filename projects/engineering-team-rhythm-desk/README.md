# Engineering team rhythm desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://engineering-team-rhythm-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A new engineering manager inherits a team and needs to know three things before changing
anything: how it works today, who has not had a one-on-one, and whether the team can trust
its plan. This page works through each for three sample teams.

**Live demo: [engineering-team-rhythm-desk-demo.tanglement.ai](https://engineering-team-rhythm-desk-demo.tanglement.ai)**

The teams, people and figures are invented.

![A team's observed practices, proposed changes and who has signed them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-team-rhythm-desk/docs/main.webp)

## Try it

1. The page opens on **Long-tenured team, informal habits**. If an earlier visitor changed it, press **Reset this team**. In section 1, find "One intake queue for engineering requests". Press Sign as CTO, then Sign as Dana. The row turns to agreed.
2. In section 2, five people are overdue a one-on-one. Press **Mark held** on Omar's row. The overdue count falls to four.
3. In section 3 the page says the team has little reason to trust its plan, gives three reasons and says what to commit instead.
4. Press **Team with a rhythm that works**. Both changes are agreed, nobody is overdue and the plan is trusted.
5. Press **Modernization starts, plan is too big**. Five changes are agreed, and the page says to start with three.

## What it does

| Part | What it does |
|---|---|
| Team tabs | Switches between the three sample teams |
| How the team works today, and what is agreed | Practices marked keep, change or unknown with evidence, and proposed changes with who has signed |
| One-on-ones and expectations | Days since each one-on-one, who is overdue and who has no written expectations |
| Planning cadence and trust in the plan | Six cycles of committed against delivered, and a verdict on the next plan |

## Why it is built this way

- **A change needs two signatures.** It counts as agreed when both the CTO and the lead of its area have signed, and the server refuses a signature under another name. The limit: there is no sign-in, so a visitor can press either button.
- **Practices that work are shown too.** Each observed practice carries a verdict and its evidence. A change in an area with no practice marked change gets a note. The limit: the note says the area's practices are all worth keeping even where none were recorded.
- **Three changes at a time is advice.** When more are agreed, the headline says to start with the first three in the list and queue the rest. The page does not stop further signing.
- **Plan trust comes from delivery.** Each of the last four cycles must reach 80 percent of its commitment, the next plan must fit capacity, and the gaps between planning sessions may differ by 3 days at most. The safe commitment is capacity times the median delivered share of all six cycles, and the advice names no more than the plan. The limit: it counts points, not what the work was.

![Committed against delivered over six cycles, with the reasons the plan is not trusted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/engineering-team-rhythm-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One page in the browser] --> A[FastAPI app]
  A --> M[Sign-offs and held one-on-ones, in memory]
  A --> E[engine.py: the three reports]
  E --> D[data.py: three teams]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own inline script |
| Data | Python lists in `data.py`, with sign-offs held in memory |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer and a clone of this repository.

```bash
cd projects/engineering-team-rhythm-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn rhythm.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Privacy:** there is no sign-in. Sign-offs and held one-on-ones are shared by all visitors until someone resets the team or the app restarts.
- **One-on-ones:** overdue when the last one is more than 14 days before the fixed date 2026-12-14. Mark held records that date. Written expectations cannot be edited here.
- **Data:** three teams written by hand in `data.py`.
- **API:** `/api/teams` lists them, and `/health` answers with a status and version.
- **Tests:** they cover signing, a wrong signer, overdue one-on-ones, reset, the queue rule and plan trust.
- **Not included:** no model, no database, no link to a calendar or tracker.
