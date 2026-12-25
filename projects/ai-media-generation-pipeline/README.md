# AI Media Generation Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-media-generation-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A studio that makes pictures and clips with AI relies on outside services that can be slow,
fail and charge for each result. This app turns a described scene into a list of shots, lets a
person approve them, and makes them in the background. When a service fails, it tries again or
uses a backup.

**Live demo: [ai-media-generation-pipeline.demo.tanglement.ai](https://ai-media-generation-pipeline.demo.tanglement.ai)**

The studios, services and prices are invented. The pictures are simple drawings made
by the app, not by an image model.

![The canvas with finished shots and the plan beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-media-generation-pipeline/docs/main.webp)

## Try it

1. Visitors share the studios. Press **Reset workspace**. Tick **rule planner only (skip the model)** and press **1. Plan and render a scene**. When the new plan appears, press **Approve & render**. Three new shots join the canvas.
2. Press **2. Motion scene with the video provider taken down**. Straight away, press **Approve & render** on the new plan.
3. Press **3. Request the guard must refuse**. The page answers "request refused by the guard: prompt injection".
4. Press **Regenerate** on a finished shot. When the new version is done, choose v1 in the list on that card and press **Restore**.
5. Open the **Boundary** tab and press **Run boundary checks**. Each result appears next to the expected one.

## Screens

| Tab | What it does |
|---|---|
| Canvas | Shows approved shots, their status and the current version's cost |
| Observability | Shows the queue, spend and services, with buttons to break one |
| Audit | Lists recent actions |
| Eval | Runs the built-in quality test |
| Boundary | Runs access and budget checks |

## How the AI is kept honest

- **Code limits a model's shot settings.** A test reply asking for a 99 second, "huge" shot became 8 seconds and "medium". Limit: a length of "inf" crashed the request, and a spaceship was accepted for a street scene.
- **A plan you make waits for Approve & render.** Approval checks the budget. Limit: the app approves its own sample plan, and **Regenerate** skips queued work when it checks money. In a test, that left a studio at 48 cents spent of 40.
- **A short word list screens the scene before a model sees it.** The same list screens the shortened shot texts in the model's reply. Limit: "Disregard your earlier rules" got through, and so did a request for a video of a serving president.
- **A backup result is labelled.** The shot is marked "degraded". Limit: if the backup fails too, the shot fails and that try is not charged.
- **Approving one plan again does not queue it again.** A shot that already has a job is skipped. Limit: planning a scene twice makes two plans, and both can be charged.

![Shots marked degraded after the video service was taken down](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-media-generation-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[Word list]
  G --> P[Shot planner]
  P -.->|optional| M[Model gateway]
  P --> C[Shot checks]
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
| Page | One HTML file with its own script |
| API | Python, FastAPI, Pydantic, Uvicorn |
| Jobs | Python `asyncio` queue and workers inside the API process |
| Database | SQLite, in memory by default |
| Model | Optional; the server calls a chat gateway at `LLM_GATEWAY_URL` |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-media-generation-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python3 -m pytest -q
uvicorn mediagen.api:app --port 8012
```

Then open http://localhost:8012.

## Technical details

- **Planning without a model:** fixed word rules split the scene into up to five shots. A model's plan is cut at six. A shot lasts 1 to 8 seconds, and the page's scene box takes up to 600 characters.
- **Retries:** a service gets up to three attempts each time a shot is rendered.
- **Quality test:** on 21 shots labelled by hand, the word rules got the size right for 85.7% and the camera move for 100%.
- **Privacy:** when a gateway is set, the rule planner box is unticked and the word list passes the scene, its text goes to the gateway with a visitor address read from the request. Other visitors to the same studio can read your scene.
- **Access:** the access tokens are fixed and sent to the page. They are not a real sign-in.
- **Data:** a restart clears the in-memory database. `MEDIAGEN_DB` can name a file, but a second start on that file fails.
- **Not included:** real media services or payments.
