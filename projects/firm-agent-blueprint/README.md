# Plaintiff firm agent blueprint

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://firm-agent-blueprint-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small injury law firm wants AI help and does not know where to start. This app shows where its
cases wait, ranks six possible agents, runs one that chases records and bills, and checks it on
closed files where the answer is known.

**Live demo: [firm-agent-blueprint-demo.tanglement.dev](https://firm-agent-blueprint-demo.tanglement.dev)**

The firm, its clients and its data are invented.

![Each step of a case, who does it and how long it takes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-agent-blueprint/docs/main.webp)

## Try it

1. The page opens on **1. How work moves**. The line above the table names medical records requests, at 59 days. It says 4 of 10 steps are usually done by someone the office manual does not name.
2. Open **2. What to build first**. The records chaser is ticked and ranked first: 732 staff hours a year for 2 weeks of building. Change its share of hours to 30, and it drops to second.
3. Open **3. Run the first agent** and press **Run agent** on the Rivera file. Cedar Spine Clinic is overdue after 47 days, and nobody has asked Harbor Point Imaging for its bill. Draft letters appear below.
4. Open **4. Check on closed files** and press **Check 40 closed files**. It caught 22 of 23 missing providers. The missed one appears in its note as "the MRI place".

## Screens

| Screen | What it shows |
|---|---|
| How work moves | Days, staff hours and rework for each step, and who does it compared with the manual |
| What to build first | Six agents with hours saved and build weeks, and a short spec for each ticked one |
| Run the first agent | A case note you can edit, what is on file, what is missing and draft letters |
| Check on closed files | Providers caught, missed and wrongly flagged |
| Who is using it | Eight weeks of use by six people, with a next action for each |

## How the AI is kept honest

- **The model can add names, not set a status.** Rules compare each name with the documents and requests on file. A name it adds can still turn a complete file into one that is not ready.
- **A suggested name has to be in the note.** It must also look like a provider: capitalised words with a known ending, such as Clinic or Imaging. Part of a longer name can pass: "Ridge Hospital" was accepted from a note about Mercy Ridge Hospital.
- **The letters are drafts for a person to send.** The app has no way to send them. It also does not record who approved one.
- **A refused connection to the model falls back to name rules.** An HTTP error does too, and the page says so. Some badly formed replies make the run fail instead.
- **The closed-file check shows its miss.** It uses the name rules without a model. The files are generated from a few sentence patterns, so the score says little about real notes.

![The records chaser's list of missing items, with draft letters](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/firm-agent-blueprint/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  L[Activity log] --> M[Map of steps]
  L --> P[Ranking of agents]
  N[Case note] --> R[Name rules]
  N --> A[Language model, optional]
  A --> V{Passes the name check?}
  V -->|yes| K[Compare with documents and requests]
  V -->|no| X[Listed as rejected]
  R --> K
  K --> D[Missing items and drafts]
  C[Closed files] --> R
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One HTML page with plain JavaScript |
| Data | Sample matters and usage figures written in the code; activity log and closed files generated from fixed seeds |
| Model | Optional, over a chat completions request |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. From this project's folder:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn blueprint.api:app --port 8080
```

Open http://localhost:8080. `LLM_GATEWAY_URL` turns the model on. The request carries no key or model name, so point it at a gateway that adds them.

## Technical details

- **Ranking:** hours saved are staff hours in the log times a share you can change. The shares and build weeks are planning guesses, not results.
- **Cases per attorney:** the forecast assumes that staff time is what limits how many cases the firm takes.
- **Missing items:** a provider needs records and a bill. A name ending in Ambulance or Pharmacy needs only a bill.
- **Name reading:** the rules miss lower-case names and unknown endings such as Wellness Center, so a file can wrongly say ready.
- **Not treated:** a provider with nothing on file can be skipped when the note says never went, cancelled or declined. Another provider named nearby can be skipped with it.
- **Privacy:** with a model on, the note and the client address the server sees go to the gateway. The app has no database.
- **Dates:** the app uses one fixed day as today, so waiting days stay the same.
- **Not included:** sign-in, a case management link, sending of letters, and working versions of the other five agents.
