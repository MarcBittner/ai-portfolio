# AI Capability Pathway Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-capability-pathway-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Someone who sells AI training to employers has loose interview notes and has to turn them into an
offer: who needs which skill, at what level, and what the course catalog already covers. This
planner turns the notes into a list of needs, holds approval until the gaps are decided, and ranks
which courses to build, change or drop.

**Live demo: [ai-capability-pathway-planner-demo.tanglement.dev](https://ai-capability-pathway-planner-demo.tanglement.dev)**

The employers, notes, courses and figures are invented.

![The blueprint: each need with the note it came from, its coverage and a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-capability-pathway-planner/docs/main.webp)

## Try it

1. On **1. Employer discovery**, keep **Brightwater Health** and press **Find capability needs**. If a model is connected this can take up to 45 seconds. The blueprint opens with six needs, each quoting its note.
2. Press **Approve blueprint**. It is refused, with a list of gaps to decide and success measures to add.
3. Press **Fill suggested decisions and measures**, then **Approve blueprint**. The approved pathway lists the training for each workforce group, in three tiers.
4. Open **3. Evidence and roadmap**. Each course has a call of Keep, Improve or Retire, with the reason under it.
5. Move **Differentiation** to 5. The work item "Develop: Supervising AI agents" climbs from fourth to second.

## Screens

| Screen | What it does |
|---|---|
| Employer discovery | Shows the notes of one of three employers, takes extra notes and finds the needs in them |
| Pathway blueprint | Lists each need with its group, level, coverage and decision, and checks it before approval |
| Evidence and roadmap | Gives a call on seven courses and ranks the work items by four weights you can move |

## How the AI is kept honest

- **The quote comes from the notes, not from the model.** The model returns a note number and codes, and the server looks the sentence up itself. A line with an unknown note, skill, group or level is dropped. This proves where a need came from, not that the skill was read correctly.
- **The rules read first and the model reads second.** Where the model picks a different skill, the page offers its reading as a button and keeps the rules' choice until a person presses it. If both pick the same skill but a different group or level, the page counts that as agreement and does not show the difference.
- **Approval is refused while a gap is open.** A need the catalog does not cover needs a decision, and each need in scope needs a success measure. The check wants a measure to be there, and does not judge whether it is a good one.
- **Course calls and roadmap scores are plain rules.** Courses are judged on skill gain and use on the job, and the roadmap is a weighted average. The limits are printed on the page. They are chosen numbers, not findings from real learners.
- **It works without a model.** If no model answers, the keyword rules stand alone and the page says so. A note with none of the known keywords is then listed as not read.

![Course calls and the roadmap, reordered by the weights](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-capability-pathway-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> K[Keyword rules]
  A -->|if an endpoint is set| M[Language model]
  M --> P[Check note number and codes]
  K --> R[Needs with quotes]
  P --> R
  R --> G[Coverage and approval gate]
  G --> W[Pathway by group and tier]
  C[Course catalog] --> G
  C --> E[Course calls and roadmap]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | JavaScript and HTML with no build step |
| Data | Python constants, with no database |
| AI | Optional chat endpoint, set by address |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m pathways
```

Then open http://localhost:8080. To add a second reader, set `LLM_GATEWAY_URL` to an address that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** the server keeps no blueprint. Your needs, decisions and extra notes live in the browser tab and go when you reload. With a model connected, the notes are sent to that endpoint.
- **Limits:** up to 12 notes of 400 characters each. The model call has a 45 second timeout.
- **Code:** `discovery.py` reads the notes, `planning.py` holds the coverage, approval, course and roadmap rules, and `data.py` holds the invented data.
- **Coverage:** a course covers a need when it teaches the skill to that group at that level or higher. Otherwise the planner suggests adapting the nearest course, or building a new one if the skill is not taught.
- **Roadmap demand:** counted from the notes of the three sample employers. Notes you add do not change it.
- **Tests:** note reading, checks on model output, the approval gate, course calls and roadmap order. They run without a model.
- **Not included:** sign-in, saved blueprints and real learner data.
