# Campaign Handoff Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-handoff-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

In a pharma media agency, a campaign passes through seven stages, and each handoff can lose days. A
process engineer needs to know where work waits, who has too much of it, and which fix is worth
making first. This app reads a work export, answers those three questions, and stops an incomplete
piece before it goes to review.

**Live demo: [campaign-handoff-desk-demo.tanglement.dev](https://campaign-handoff-desk-demo.tanglement.dev)**

All campaigns, people and dates are invented.

![The stage table, with medical, legal and regulatory review as the slowest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-handoff-desk/docs/main.webp)

## Try it

1. Open **1. Where work waits**. Medical, legal and regulatory (MLR) review is the slowest stage: 10.5 days a task, with 5.1 of them waiting.
2. Open **2. Who is overloaded** and press **Recommend moves**. Two tasks move to people with the skill and the hours. One person is still 3 hours over, and the page says to escalate.
3. Open **3. Fix the handoff** and choose the physician email for Campaign 25. **Send to MLR review** is disabled, because two items fail.
4. Press **Mark fixed** on both items, then **Send to MLR review**. The piece is sent.
5. Press **Write the SOP** to get the written steps for the teams.

## Screens

| Screen | What it does |
|---|---|
| Where work waits | Total days, send-backs and hand work for each stage, a bar that splits the days into waiting and working, and a box for your own CSV |
| Who is overloaded | Planned hours against capacity for six people, with suggested moves |
| Fix the handoff | A check of six items before review that lists the ones that fail, its expected effect, and the written steps with all six |

## Why it is built this way

- **An incomplete piece is not sent.** The server checks the six items again when you press send, so a direct request for a failing piece is refused too. An item passes when a person presses **Mark fixed**. The app does not look at the piece itself.
- **A move needs the skill and the spare hours.** Tasks move whole, largest first, to the person with the most room. When nobody fits, the page says to escalate. The planner does not split a task or free up a person by moving their work first.
- **The expected effect is counted from past reviews.** Of 13 pieces sent back from review, 10 came back for a reason on the checklist. Without that rework, time in review drops from 5.5 to 3.4 days. This is an estimate, and assumes each caught item does not come back.
- **A bad export is refused with a reason.** Missing columns are named, and a bad date or number is reported with its line. Your file changes the first screen only. The other two keep the sample data.

![What a checklist would have caught in past reviews, and the written procedure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-handoff-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Work export, CSV] --> P[Row checks] --> A[Stage numbers]
  W[Next week's tasks] --> M[Move planner]
  H[Past send-backs] --> F[Checklist and expected effect]
  A --> B[Browser page]
  M --> B
  F --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.12, FastAPI, one HTML page |
| Data | Sample rows in memory, made from a fixed seed |
| Numbers | Python standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/campaign-handoff-desk`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn handoffdesk.app:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** there is no sign-in. A pasted export goes to the server, is counted there and is not stored.
- **Days:** calendar days, weekends included. Working time in a stage includes its rework.
- **Limits:** an export can hold up to 5,000 rows and 1 MB of text.
- **Data:** 168 tasks from 24 campaigns. The checklist state is shared by visitors. **Reset sample data** or a restart puts it back.
- **Tests:** cover the slowest stage, the export and its errors, the moves, the blocked send and the expected effect.
- **Not included:** sign-in, a link to a work management tool, a stored history of uploads.
