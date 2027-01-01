# Prototype to fab roadmap

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://prototype-to-fab-roadmap-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![Angular](https://img.shields.io/badge/Angular-DD0031?logo=angular&logoColor=white)](https://angular.dev/)

A manager leads software engineers and data scientists who build software for chip factories. Models,
features and fixes for old versions all need the same few people. This app shows what will miss its release,
who the work waits for, and which few changes save the most.

**Live demo: [prototype-to-fab-roadmap-demo.tanglement.dev](https://prototype-to-fab-roadmap-demo.tanglement.dev)**

The team, the roadmap, the costs and the finished work are invented.

![The roadmap with the items likely to miss their release and three advised changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-to-fab-roadmap/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. 4 of 8 items are on track and $441k is at risk.
2. Under **What to change this week**, press **Make all of these changes**. One support day moves, one report stops, and the etch model goes to the top. Now 6 of 8 are on track and $146k is at risk.
3. Under **If the week goes wrong**, press **Fail validation**. The etch model goes back to its data scientist. Risk rises to $315k.
4. Read the new advice: "Write Etch endpoint model with AI". At the start it put $55k more at risk. Now it takes $62k away, because there is model work to write.
5. Press **Write Monday note**. The note for product management and field engineers says who wrote it.

## What it does

| Part | What it does |
|---|---|
| What to change this week | Lists one to five changes worth making |
| The quarter, item by item | Shows work, waiting and the release freeze.. Press one to change it |
| If the week goes wrong | Fails a validation, or sends a person to a customer site |
| Where AI-assisted work moves a release | Compares writing days saved with checking days added, per item |
| Who is overloaded | Days asked against days left, and who waits for whom |
| Use your own roadmap | Takes three pasted tables and names the line of a fault |

## How the AI is kept honest

- **AI-assisted work is judged by the release, not by typing speed.** The pace comes from a list of finished steps, by hand and with AI. In the sample AI speeds up C++ work and doubles its review time. The limit: a team that plans AI work differently will mislead it.
- **Too little evidence means no advice on AI.** AI is advised for an item only when each sort of step left in it has five finished examples by hand and five with AI. The limit: five is a low bar.
- **The advice is replayed, not guessed.** Each change is tried in 240 runs of the quarter, and two roadmaps get the same luck, so only the change differs. The limit: it takes the best change one at a time, so a better set can exist. On the sample its first two were within 10% of the best pair.
- **The rules of the team hold for the advice too.** Code is not reviewed by its writer, a model is not validated by its builder, and a protected item is not stopped. The limit: it knows only the listed steps.
- **A model may write one paragraph, and code checks it.** A foreign number, a promise, or silence about a stopped item sends the text away. Then rules write it, and the page says so. The limit: other wrong sentences can pass.

![After a failed validation: the new advice and the delayed model](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/prototype-to-fab-roadmap/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Angular page] -->|roadmap and changes| A[FastAPI]
  A --> C[changes.py: team rules]
  C --> S[schedule.py: day by day replay in NumPy]
  S --> V[advice.py: best few changes]
  A --> N[note.py: note and checks]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Angular, TypeScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Replay | NumPy |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/prototype-to-fab-roadmap
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
npm run build
cd ..
uvicorn fabroadmap.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores no roadmap. The page keeps it in the browser tab and sends it with each request. Recent answers stay in memory briefly.
- **Model settings:** `LLM_GATEWAY_URL`, `LLM_MODEL` and `LLM_API_KEY`. A connected model sees item names and roles.
- **Limits:** 20 items, 8 steps each, 20 people.
- **Tests:** schedules worked out by hand, a second plain version of the replay, wrong tables and a dead gateway.
- **Assumptions:** one person does one step at a time, support takes an even share of each day, and one release late costs half of a miss.
- **Left out:** pull requests and scores per person.
- **Main choice:** a replay with past overruns. A solver could find a better plan, but is harder to explain.
- **At ten times the size:** a job queue for replays, and tables from the ticket system.
- **People's data:** the sample uses roles. Real names make it staff data: tell the staff, and ask a works council where there is one.
