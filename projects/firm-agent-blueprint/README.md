# Plaintiff firm agent blueprint

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://firm-agent-blueprint-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small injury law firm wants AI help and does not know where to start. This app shows where its
cases wait, ranks six possible agents by hours saved, runs the first one on a case file, and checks
it on closed files where the right answer is known.

**Live demo: [firm-agent-blueprint-demo.tanglement.dev](https://firm-agent-blueprint-demo.tanglement.dev)**

The firm, its clients and its data are invented.

![Each step of a case, who does it and how long it waits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-agent-blueprint/docs/main.webp)

## Try it

1. The page opens on **1. How work moves**. The longest step the firm can act on is medical records requests, at 59 days. 4 of 10 steps are usually done by someone other than the manual says.
2. Open **2. What to build first**. The records chaser is ticked and tops the list: 732 staff hours a year for 2 weeks of building. Change its share of hours, and the figures follow.
3. Open **3. Run the first agent** and press **Run agent**. The Rivera file is not ready: one clinic is overdue after 47 days and one bill was not requested. Two draft letters are written.
4. Open **4. Check on closed files** and press **Check 40 closed files**. It caught 22 of 23 missing providers. The miss was a note that said "the MRI place".

## Screens

| Screen | What it shows |
|---|---|
| How work moves | Days, staff hours and rework for each step, and who does it against the manual |
| What to build first | Six agents with hours saved, build weeks and a short spec |
| Run the first agent | A case note you can edit, the documents on file, what is missing and draft letters |
| Check on closed files | The agent's catches, misses and false alarms on 40 files |
| Who is using it | Eight weeks of use by six people, with a next action for each |

## How the AI is kept honest

- **The model suggests names, code decides what is missing.** A language model may only list provider names from the note. Whether a bill is missing or overdue comes from rules on the documents and requests. With no model, name rules read the note.
- **A name must be in the note, word for word.** It must also end in a known business word such as Clinic or Imaging, and other suggestions are listed as rejected. Two gaps remain. In a test, part of a longer name was accepted as another provider, and a wellness center was not caught, so that file still said ready.
- **The agent drafts, a person sends.** It writes letters for overdue and unrequested items. The app has no way to send them, and does not record who approved one.
- **The check includes a miss.** The 40 closed files hold nicknames that the name rules cannot read, and the result shows the one that got away. The check uses the name rules alone, so it says nothing about how well a model does.

![The first agent's list of missing bills, with draft letters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-agent-blueprint/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  L[Activity log] --> M[Map of steps]
  L --> P[Ranking of agents]
  N[Case note] --> R[Name rules]
  N --> A[Language model, optional]
  A --> V{In the note, known ending?}
  V -->|yes| K[Compare with documents]
  V -->|no| X[Rejected]
  R --> K
  K --> D[Missing items and drafts]
  C[Closed files] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One HTML page with plain JavaScript |
| Data | Built in memory from fixed seeds |
| Model | Optional, over a chat completions request |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn blueprint.api:app --port 8080
```

Then open http://localhost:8080. `LLM_GATEWAY_URL` turns the model on. The request carries no key and no model name, so it needs a gateway that adds them.

## Technical details

- **Ranking:** hours saved are staff hours in the log times a share you can change. The shares and build weeks are planning guesses, not results.
- **Cases per attorney:** the forecast assumes that staff time is what limits how many cases the firm takes.
- **Missing items:** a provider needs records and a bill, except an ambulance or a pharmacy, which needs only a bill. A request is overdue after 30 days.
- **Not treated:** a provider in the note is skipped if each sentence about it says the client never went, cancelled or declined.
- **Privacy:** with a model on, the note and the caller's address go to the gateway. The app saves neither.
- **Dates:** the app uses one fixed day as today, so the waiting days stay the same.
- **Not included:** sign-in, a case management link, sending of letters, and the other five agents, which exist as specs.
