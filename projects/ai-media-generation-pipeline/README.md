# AI Media Generation Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-media-generation-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A studio that makes pictures and clips with AI depends on outside services that are slow, fail
often and charge for each result. This app turns a described scene into a list of shots, lets a
person approve them, and makes each one in the background. When a service fails, it tries
again or switches to a backup, and says so.

**Live demo: [ai-media-generation-pipeline.demo.tanglement.ai](https://ai-media-generation-pipeline.demo.tanglement.ai)**

The studios, services, prices and failures are invented. The pictures are simple drawings made
by the app, not by an image model.

![The canvas with finished shots and the plan beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-media-generation-pipeline/docs/main.webp)

## Try it

1. Press **1. Plan and render a scene**, then **Approve & render**. Three shots appear on the canvas and move from queued to running to succeeded.
2. Press **2. Motion scene with the video provider taken down**, then **Approve & render** on the new plan. The shots still arrive, marked "degraded", because the backup service made them.
3. Press **3. Request the guard must refuse**. The page answers "request refused by the guard: prompt injection".
4. Press **Regenerate** on a finished shot. A second version appears, and **Restore** brings back the first.
5. Open the **Boundary** tab and press **Run boundary checks**. Five requests run, and each result is shown next to the expected one.

## Screens

| Tab | What it does |
|---|---|
| Canvas | Shows the shots with their status, service, time and cost |
| Observability | Shows the queue, spend and state of the services, with buttons to break one |
| Audit | Lists who did what, and marks changes that involved AI |
| Eval | Runs the built-in quality test and shows the scores |
| Boundary | Tries requests that should be refused, such as reading another studio's work |

## How the AI is kept honest

- **The model suggests shots, and code corrects them.** A test reply with a 99 second shot and a "huge" size became 8 seconds and "medium", with a note on the plan. Limit: code checks the form, not the sense. A reply about a spaceship was accepted for a quiet street scene, so a person has to read the plan.
- **Making shots waits for a person to approve the plan.** The approval checks the studio's budget first. Limit: this holds for new plans. Pressing **Regenerate** on several shots at once went past the budget in a test: 48 cents spent of 40.
- **Known bad requests are refused before a model sees them.** The same filter runs on the model's reply. Limit: it is a short word list. "Disregard your earlier rules" got through, and so did a request for a video of a serving president.
- **A backup result is labelled as one.** After three failures in a row, the app stops calling a service for a while and sends its shots to the backup. Limit: if the backup is down too, the shot fails and costs nothing.
- **Approving a plan twice does not pay twice.** Six approvals sent together created one set of jobs. Limit: work on hand is lost on a restart, because the queue lives in memory.

![Shots marked degraded after the video service was taken down](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-media-generation-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[Shot planner]
  P -.->|optional| M[Model gateway]
  P --> C[Checks and guard]
  C --> D[(SQLite)]
  A -->|approved shots| Q[Queue]
  Q --> W[Four workers]
  W --> V[Mock services and backups]
  W --> D
  W -->|live events| B
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with its own script, no framework |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Jobs | Python `asyncio` queue and workers inside the API process |
| Live updates | An event stream from the API to the page |
| Database | SQLite, in memory unless `MEDIAGEN_DB` names a file |
| Model | Optional; the server calls a chat gateway at `LLM_GATEWAY_URL` |
| Tests | pytest, and Ruff for linting |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/ai-media-generation-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
uvicorn mediagen.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Planning without a model:** fixed word rules split the scene into shots. A plan has at most six shots, each 1 to 8 seconds long.
- **Retries:** a service gets up to three attempts per shot, with a short wait between them.
- **Quality test:** on 21 shots labelled by hand, the word rules got the size right for 85.7% and the camera move for 100%. The set is small, so this does not measure quality on new scenes.
- **Privacy:** the scene text goes to the model gateway with the visitor's network address. Tick "rule planner only (skip the model)" to avoid that.
- **Access:** the three access tokens are fixed and visible in the page. They are not a real sign-in, and visitors share the same two studios.
- **Tests:** `tests/` covers planning, retries, backups, billing, access and the quality test.
- **Not included:** real image or video services, accounts, payments, and a queue that survives a restart.
