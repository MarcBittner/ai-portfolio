# Fab model rollout desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fab-model-rollout-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)](https://angular.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A data scientist's fault detection model works in a notebook, on wafers from one chip factory. The
manager has to decide which customer factories may switch it on. This app scores the same wafers in
the notebook's way and the product's way, at six fabs, and shows which work opens the most fabs in
the days that are left.

**Live demo: [fab-model-rollout-desk-demo.tanglement.dev](https://fab-model-rollout-desk-demo.tanglement.dev)**

The fabs, wafers, faults and day estimates are invented.

![The board of six fabs with five checks each and the recommended work](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fab-model-rollout-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. One of six fabs may switch alarms on today. Look at **Corran Flats**: 0.0% false alarms, yet it is on hold.
2. Press **Corran Flats**. The product reads only the first part of the etch step, so 13 wafers the notebook flags would pass with no alarm.
3. Press **Replay the recommended plan**. The wafers are scored again with three pieces of work done, and four fabs switch on.
4. Press **Brackwater**. The same fix brought it from hold to a silent run and uncovered 7.0% false alarms. The last line of **What would open this fab** shows what else it needs.
5. Move the **Promised** tick from Dunmere to Brackwater. The recommended plan changes.

## What it does

| Part | What it does |
|---|---|
| Work before code freeze | Takes your engineer and data scientist days and recommends work, with the reason for each fab left out |
| Inside | The five checks in words, one telling wafer trace, the score of each judged wafer and the code |
| What would open this fab | Replays single pieces of work, and the cheapest set that switches alarms on |
| Note for the field engineer | Writes the decision for one fab, with the reasons and the work it depends on |
| Check your own scores | Applies four of the checks to a pasted table of wafers |

## How the AI is kept honest

- **The two scorers are separate code.** The notebook's T-squared score is in `notebook.py`, the product's in `product.sql`. They must agree within a thousandth of the alarm limit. The limit: the SQL runs in SQLite here, not in a fab's own database.
- **Training wafers do not count.** The first six lots of a fab set up models and limits. The checks use the 20 lots after them. The limit: slow drift over months is not tested.
- **A perfect score on few wafers is not proof.** Five of five bad wafers caught proves a catch rate of at least 54.9%, and the rule wants 80%. The limit: the bound treats wafers as independent, and false alarms are judged on the measured rate alone.
- **The plan is replayed, not guessed.** Each set of work is scored on the recorded wafers first. The limit: the days are your estimates, and the replay does not test installation.
- **A language model may only word the note.** Code checks the fab, the decision, the line on today's limits, the work to finish first and the numbers. A refused draft gives way to the rule-written note, and the screen says why. The limit: a wrong sentence without a made-up number can pass.

![Inside a fab where the product misses a bad wafer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fab-model-rollout-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Angular page] --> A[FastAPI]
  A --> D[desk.py: replay and explain]
  D --> R[rules.py: five checks]
  D --> P[plan.py: best work in the days left]
  T[data.py: invented traces] --> S[(SQLite)]
  S --> Q[product.sql: product score]
  T --> N[notebook.py: notebook score]
  Q --> D
  N --> D
  A --> L[notes.py: note and check] -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular, TypeScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Scoring | NumPy, SciPy, SQL in SQLite |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/fab-model-rollout-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn rolloutdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** settings stay in the browser tab and travel with each request. A pasted table is judged in memory and not stored. With a gateway set, it receives the text of the note.
- **Limits:** a pasted table may hold 5000 wafers. The sample seed was picked so that each check fails at some fab; the same data is rebuilt at each start.
- **Assumptions:** bad wafers are confirmed by measurement after the etch. The 80% and 2% limits are examples.
- **Main choice:** the planner prices each useful combination. A ranking by value per day pays for a shared fix more than once.
- **Left out:** sign-in, several models at once, staff names and a view of AI tool use by the team.
- **At ten times the size:** the planner would need an integer solver, and scoring would move to a job.
- **People's data:** the sample holds none. Real wafer data falls under the customer's contract and would stay on servers it allows.
