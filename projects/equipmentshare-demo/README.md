# Monthly delivery review for four engineering teams

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/scripts/not-live-demos.txt)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering manager has to tell the business which promises are on track and what to change.
This app reads six weeks of pull requests (proposed code changes) for four teams, finds where
each team's time goes, and prints a one-page review.

**Live demo: [not running at the moment](https://github.com/MarcBittner/ai-portfolio/blob/main/scripts/not-live-demos.txt)**

It runs on your own computer with the commands under Run it. All teams, people, pull requests and
commitments are invented.

![Commitments on track and four team cards with their slowest stage](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/equipmentshare-demo/docs/main.webp)

## Try it

Start the app (see Run it) and open localhost port 8080.

1. The first page shows 3 of 5 commitments on track. Press the **In-cab driver safety** card.
2. Read **US/UK review handoff**: the review hours lost each week to time zones, then a replay with a second reviewer in each zone.
3. Under **Try a proposal**, press **Blames the engineers' coding speed**. It is rejected, with the reason.
4. Press **Adopt these targets (simulated)**, then **Business review (printable)**. The review marks that team's targets as adopted.
5. Back on the app tab, press **All teams**, then **Fleet service and maintenance**. It says **No target proposed.**

## Screens

| Screen | What it does |
|---|---|
| All teams | Commitments planned against delivered, and a card for each team: cycle time (first work to release), merged changes and release windows a week, the slowest stage after coding if one stands out, and time-zone loss |
| Team | Hours per stage, review handoff across time zones, the eight oldest open pull requests, two targets with a plan or the reason there are none, proposals to check, and a list of what you adopted |
| Business review | A printable page with commitments, each team's baseline, its targets and the process change |

## Why it is built this way

- **Code checks the targets.** A proposal passes when it names the slow stage found in the data and sets exactly two of the three delivery measures, each at least 20 percent better than today, rounded to one decimal the stricter way, and no better than double the figure shown (or half, for time). Its limit: it does not judge whether the plan can work, and it accepts a different pair of measures from the one the page suggests.
- **The page can decline to set a target.** It names a slow stage when a team has at least 20 pull requests and one stage after coding takes at least 1.2 times as long as the next. Fleet service does not, so it gets none. Its limit: both thresholds are fixed numbers, not a statistical test.
- **Time-zone loss is replayed from working hours.** It is the review wait beyond what a reviewer in the author's own zone would have caused. Its limit: working hours are weekdays 9 to 18 with December clock offsets and no holidays, and the replay assumes a second reviewer answers as fast as the first.
- **Adopting is simulated and kept per visitor.** A browser cookie picks your list, kept in the server's memory, and nothing is sent anywhere else. Its limit: the list is short-lived. Reloading the app page or pressing **Reset demo** empties it, and it does not survive a server restart.

![A team page with stage times, the time-zone replay and the two checked targets](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/equipmentshare-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  H[Seeded pull request history] --> M[Measures and target check]
  A --> M
  A --> S[(Visitor state in memory)]
  A --> E[Printable review page]
  M --> E
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | one static HTML file with an inline script; the review page is built in Python |
| Data | pull requests built from fixed seeds, commitments typed into the code, no database |
| Tests | pytest, and a small offline set of right and wrong answers |

No AI model is called.

## Run it

You need Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m t3review.evaluate
PYTHONPATH=src uvicorn t3review.api:app --port 8080
```

## Technical details

- **Privacy:** no accounts. Under a random cookie value the server keeps a record of what you adopted, with the team, targets and time. It holds at most 500 visitors and drops the oldest.
- **Data:** pull request history is built from a fixed seed for each team, so it is the same on every start. The commitments are written by hand. The authors and reviewers work in US Pacific, US Eastern or UK hours.
- **On track:** a commitment is at risk when delivered is more than 10 points behind planned.
- **Offline gate:** `evaluate.py` checks that three teams get targets that pass, one gets none, and six wrong proposals are rejected. It exits 1 on a failure.
- **Health:** `GET /health` reports the version and the number of teams and merged pull requests.
- **Not included:** no connection to a code host or a planning tool, no login, and merged history for six weeks only.
