# Performance Reviews and Goals

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://review-cycle-goals-app-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

Employees set goals and review their own work, managers respond, and HR follows each team.
This app puts those steps on one page, with a view for each role.

**Live demo: [review-cycle-goals-app-demo.tanglement.ai](https://review-cycle-goals-app-demo.tanglement.ai)**

All people are invented. Visitors share the demo's data.

![Goals and reviews for one employee](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-cycle-goals-app/docs/main.webp)

## Try it

1. Press **Restore sample data** at the bottom. As "Ana Reyes", type a title in **New goal**, set the number box beside it to 50 and press **Add goal**. You read "weights would total 120; the limit is 100 (30 left)". Change 50 to 10 and press it again.
2. In **Viewing as**, pick "Devon Park (manager)", then press **Cy Webb**. Write at least 10 characters under Manager review and press "Submit manager review". It is refused: Cy has not written a self-review.
3. In **Viewing as**, pick "Cy Webb (employee)". Enter "Good half" under Self-review and press "Submit self-review". It is too short. Write a full sentence and submit again.
4. Go back to Devon, press **Cy Webb** and submit the manager review. Do this first, or step 5's summary stays empty.
5. Pick "Hana Ortiz (hr)", read the summary table and press **Close the cycle**. Switch to Ana: the sliders and the new goal form are gone. **Restore sample data** reopens the cycle.

## What it does

| Part of the page | What it does |
|---|---|
| Header | Cycle name, status and the **Viewing as** picker |
| Try this | A short walkthrough |
| Goals | Weights, progress sliders for the owner, and weighted progress |
| Self-review and Manager review | A rating from 1 to 5 and a text |
| Your reports, Open an employee | Lets a manager or HR pick a person |
| Cycle summary by team | For HR: people, average goal progress and reviews done |
| Close the cycle, Reopen the cycle | HR's switch |
| Activity log | Up to 8 entries |
| Data store line | Which store is in use, and **Restore sample data** |

The team average ignores goal weights.

## Why it is built this way

- **The server decides refusals.** Rules on ownership, review order and the closed cycle live in `service.py`, and when a save is refused the page shows the text sent back. Limit: number ranges are checked in `api.py`, and for those the page says only "That request was not valid".
- **Goal weights are capped at 100.** Before saving a new goal, the server adds its weight to the employee's existing ones. Limit: nothing locks the data between that sum and the save.
- **A manager review waits for the self-review.** The server refuses it until one is stored. Limit: the form is open before then. The text minimum is 10 characters, not a real sentence.
- **A closed cycle refuses goal and review writes.** Adding a goal, moving progress and submitting a review each check the cycle status. Limit: **Restore sample data** still works while closed, and reopens the cycle.

![A manager review refused before the self-review exists](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/review-cycle-goals-app/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page: app.js] -->|JSON, X-User header| A[FastAPI routes: api.py]
  A --> R[Rules and queries: service.py]
  R --> S[store.py]
  A --> S
  R --> D[Sample data: seed.py]
  S -->|MONGO_URL set| M[(MongoDB)]
  S -->|otherwise| K[(mongomock, in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | JavaScript, with `react.min.js` and `react-dom.min.js` (18.3.1) kept in the repository, no build step |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Data | MongoDB through `pymongo`, or `mongomock` in memory |
| Tests | pytest |
| Packaging | Docker |

## Run it

Needs Python 3.11 or newer. Run from the repository root, then open http://localhost:8900 in a browser.

```bash
cd projects/review-cycle-goals-app
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest
uvicorn reviewcycle.api:app --port 8900
```

`docker compose up --build` starts a MongoDB server and the app, which listens on port 8080.

## Technical details

- **No sign-in:** the `X-User` header names the user and is believed. `/api/reset` needs no user at all. Keep real data out.
- **Privacy:** the goal and review reads refuse an employee looking at a colleague. The activity log does not: any known user gets up to 30 entries, with goal titles and review ratings.
- **Known fault:** with `mongomock`, when Cy, Eli or Fay submits a self-review, the team summary fails until that person's manager review is in or the sample data is restored. The HR table gets no new figures.
- **Data:** `seed.py` holds six employees, two managers and one HR user, with goals and a few reviews for the employees. With `mongomock`, a restart brings them back. With MongoDB, data is kept and the seed loads at startup only if there are no people.
- **Not verified:** nothing was run against a real MongoDB server.
- **Not included:** editing or deleting reviews, or creating a new cycle.
