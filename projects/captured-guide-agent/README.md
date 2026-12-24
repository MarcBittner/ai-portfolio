# An assistant that redoes a recorded task after the screen changes

[![No live demo](https://img.shields.io/badge/live_demo-none-lightgrey)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![gunicorn](https://img.shields.io/badge/gunicorn-499848?logo=gunicorn&logoColor=white)](https://gunicorn.org/)

Someone records once how to do a task in an app, and later releases move or rename the
buttons. This in-app assistant does the task for the next person, and hands it back when it
finds no safe control.

**Live demo: [none at present, run it from the source](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/captured-guide-agent)**

The app it works in, its users and its guides are invented.

![A task finished after the buttons were renamed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/captured-guide-agent/docs/main.webp)

## Try it

Start it first with the commands under Run it.

1. The page opens on a release with reworded buttons. Press **Let the assistant do it**. It uses "Add member" where the guide says "Invite teammate".
2. Press **Replay the recording only**. The plain replay fails on the same screen.
3. Set **App release** to "New step", press **Change the number of seats**, then **Let the assistant do it**. It waits until you press **Approve and finish**.
4. Set **App release** to "Look-alike", type `Get me the September invoice` and run the assistant. It hands the task back.
5. Open the tabs **Task success eval** and **Guide library API speed**.

## Screens

| Screen | What it does |
|---|---|
| Do a task | Runs a guide on a chosen release and shows each step and screen |
| Task success eval | Scores the assistant and the plain replay on four guides and five releases |
| Guide library API speed | Compares one list endpoint written three ways, by query count and time |

## How the AI is kept honest

A model is optional. It can only suggest a control when the recorded label is not on screen. The page asks it only with the model box ticked.

- **The app's records decide success.** A run counts as done when the records hold the expected result and nothing else. The limit: the app is a state model in memory, not a real browser.
- **A suggested control is checked by code.** It is refused if it is the wrong kind, is marked or worded as destructive, shares no word with the step or its listed synonyms, or names the wrong month. The limit: these are word checks against a short list.
- **A new confirmation on seats or sign-on waits for a person.** On the "New step" release the assistant stops at a dialog the guide never saw. The limit: approval is a flag in the request, with no sign-in behind it.
- **Picking the guide needs no model.** Word rules choose it from your request. The limit: they miss some negations, so "do not use sso" still picks the sign-on guide.

![The assistant stopping at a look-alike button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/captured-guide-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> D[Django app]
  D --> R[Request rules] --> A[Step runner]
  A --> P[Simulated app]
  A -->|optional| M[Model gateway]
  M --> C[Control checks] --> A
  D --> L[Guide library] --> S[(Database file)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, Django, gunicorn |
| Page | One static HTML file with its own script |
| Data | `django.db.backends.sqlite3` file in a temporary folder, filled at start if empty |
| Model | Optional gateway, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/captured-guide-agent
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
gunicorn guideagent.web:application --pythonpath src --bind 127.0.0.1:8080
```

Then open http://localhost:8080 in a browser.

## Technical details

- **Releases:** as captured, renamed, actions moved into a More menu, a new confirmation step, and look-alike buttons.
- **Rule matcher:** it looks for a control of the same kind that shares enough words with the step or its synonyms. It takes the best one the checks allow, unless two tie.
- **Library endpoint:** 400 invented guides. The first version issues a query per row and per count. The tuned one needs two queries. The cached one keeps the page for 30 seconds.
- **Privacy:** when a gateway is used, it receives the step label, the controls on screen apart from the top links, and an address for the caller taken from the request. It does not receive your full request, though a label can carry the month.
- **Model replies:** with no gateway set, the rule matcher runs. A badly written gateway address or an unexpected reply can still cause an error.
- **Tests:** pytest covers the eval cases, values read from requests, the confirmation, destructive suggestions, the query budget and the web routes.
- **Not included:** real browser control, recording new guides and user accounts.
