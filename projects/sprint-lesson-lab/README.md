# Sprint Lesson Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sprint-lesson-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An instructor of an AI engineering course has to keep lessons current, teach with live code, and
spot which student team is in trouble before the final demo. This lab does those three jobs on
three tabs.

**Live demo: [sprint-lesson-lab-demo.tanglement.dev](https://sprint-lesson-lab-demo.tanglement.dev)**

The lessons, the answer key and the student teams are invented.

![Outdated lesson code above its replacement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sprint-lesson-lab/docs/main.webp)

## Try it

1. On **1. Adapt the sprint**, press **Sprint 4: retrieval-augmented generation**. Outdated code is shown above its replacement, and the demo steps to run again are marked.
2. Press **Explain with model** at the bottom. A short note appears, and names what wrote it.
3. On **2. Live lecture**, press **4. Measure it: hit rate and MRR**. The ranking score rises from 0.907 to 0.944 with the rerank step. Two questions are listed where the right passage is still not first.
4. On **3. Guide the teams**, press **Team Birch: recipe-planning agent**. It is not ready: its judge score fell between two runs.
5. Press **Team Cedar: clinic scheduling assistant** and **Team Atlas: lease-document question answering** to compare. The first is not ready, the second is.

## Screens

| Screen | What it does |
|---|---|
| Adapt the sprint | Scans the code on three sample lessons and proposes a replacement |
| Live lecture | Runs four cells of a search pipeline and shows the code of each |
| Guide the teams | Checks evaluation runs, the ship checklist and commits for three teams |

## How the AI is kept honest

- **Written rules find outdated code.** Seven text patterns decide, and each finding says why. The model is not asked. The limit: old code without a pattern is missed. A retired embeddings call got past it in our test, and replacements are not run.
- **A falling score blocks a team.** A drop of more than 0.03 between the last two runs means not ready, however good the latest number looks. The limit: a slow slide of 0.02 per run is not noticed.
- **Lecture cells show the code that ran.** The source on the page is read from the function behind the cell. The limit: helper functions are not shown, and the reranker is a word matcher standing in for a trained one.
- **A model's note gets a rough number check.** The reply is split into groups of digits. If a group is not in the facts, a template is shown instead and the label says so. The limits: a decimal counts as two groups, so a made-up figure can pass. With 0.66, 0.59 and 6 days in the facts, "Judge score is 6.59" got through in our test. A number written as a word, or a right number in the wrong place, gets through too.

![A team that is not ready, with the findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sprint-lesson-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> F[FastAPI routes]
  F --> D[Lesson code rules]
  F --> R[Search pipeline: BM25, rerank, scoring]
  F --> T[Team rules]
  F --> N[Note: model or template]
  N -->|optional| M[Chat model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Search | BM25, reranking and scoring in plain Python |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL`, optional |
| Page | One HTML file with its script inside |
| Tests | pytest, with ruff for style |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/sprint-lesson-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn sprintlab.api:app   # http://localhost:8000
```

## Technical details

- **Model:** without `LLM_GATEWAY_URL` the template is used, and the note says so. The request carries no API key and no model name.
- **Privacy:** the endpoint gets the facts line, and the visitor's network address in a header. Students appear as F1 to F5.
- **Data:** three lessons, 12 passages, 18 questions and three teams, written into the code. The app stores no visitor input.
- **Known fault:** the note buttons on the first and the team tab share one id. If a team is opened while the first tab still shows its button, the team button is silent, and the first tab's button writes the team's note instead of the lesson's.
- **Tests:** they cover the code rewrites, the ranking scores, the team verdicts, the template note and the number check.
- **Limits:** it does not read real course files or repositories, and has no sign-in.
