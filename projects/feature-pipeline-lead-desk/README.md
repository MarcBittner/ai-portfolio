# Feature Pipeline Lead Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://feature-pipeline-lead-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small team builds a web app that helps people answer a debt lawsuit before the court
deadline. Its engineering lead has to choose what to build first, spot who is overloaded,
and hold risky changes back. This desk puts those decisions on one page.

**Live demo: [feature-pipeline-lead-desk-demo.tanglement.ai](https://feature-pipeline-lead-desk-demo.tanglement.ai)**

The team, the tasks and the past bugs are invented.

![The pipeline board with tasks in six stages and the team figures above it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/feature-pipeline-lead-desk/docs/main.webp)

## Try it

1. Under **What to build first**, set **Engineer-days available this cycle** to 20 and press Tab. The pick becomes T3, T5, T10, T6 and T12, and the other open tasks are listed as left out.
2. Press the T4 card, then **Advance**. It is refused because the task is high risk. Press **Add second reviewer**, then **Advance** again, and it moves to QA.
3. Press the T12 card, then **Advance**. It is refused for missing evidence. Press **Attach QA evidence**, then **Advance**.
4. Press **Triage request** on the prefilled text. It comes back as high risk, with a reach estimate and the steps it needs before it ships.
5. Press **May we close it?** with no boxes ticked. The answer lists what is still missing.

## What it does

| Part | What it does |
|---|---|
| Pipeline | Tasks by stage, with owner, reviewer, days in stage and risk. A red edge marks a task past its stage limit |
| What to build first | Open tasks ranked by people helped per engineer-day, and a pick for a budget of 1 to 60 whole days |
| Team load | Build days plus open reviews, as a share of each person's capacity |
| A new request | Risk, reach and required steps for a sentence you type |
| Weekly brief | A short status for the CEO, built from the board while some work is open |
| Root cause | A four-box checklist for a bug that bounced from QA |

## How the AI is kept honest

A model is optional, used only when you tick **let a model check the risk** or **let a model reword it**.

- **A model can raise a risk level, not lower it.** The keyword rules run first. A reply that gives the level as a list makes the request fail. It does not change the reach estimate. The rules match parts of words, so "design" contains "sign" and rates as high.
- **The model's wording is checked for numbers.** In the headline, risk and action sentences, code compares the set of digit groups with the original and drops the rewrite if a set differs. Decimals, repeats, swapped places and numbers written as words can slip through.
- **The gates are plain code.** A high-risk task needs a second reviewer to leave review, and a task needs QA evidence to leave QA. The evidence is one button press. No test run or file is checked. A direct API call made before review can name the same person as both reviewers.

![A high-risk task refused at review until a second reviewer is added](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/feature-pipeline-lead-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|moves and budget| A[FastAPI app]
  A --> P[Gates, ranking, load]
  A --> T[Keyword triage]
  A --> R[Brief and checklist]
  A -.optional.-> G[Model gateway]
  P --> S[Seeded team and tasks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Model | Optional, through a gateway with a `/v1/chat/completions` route |
| Tests | pytest |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/feature-pipeline-lead-desk
pip install -e ".[dev]"
pytest -q
uvicorn lead_desk.api:app --port 8080
```

To try the model options, set `LLM_GATEWAY_URL` to the address of your gateway before the last command. The app sends no API key and no model name, so the gateway has to supply both. Without it, both options answer from the rules and say so.

## Technical details

- **State:** the page keeps your moves and the server replays them on the seed data. The server stores no board. **Reset board** clears them. A request holds at most 60 moves.
- **The pick is greedy:** it walks the ranked list and takes each task that still fits. It is not always the largest possible total. At 20 days a different set reaches more people.
- **Triage does not add a task:** the result is shown and nothing on the board changes.
- **The checklist does not block:** T6 needs QA evidence to advance, not the checklist.
- **Load:** it counts build days for tasks in inception, spec or build, plus one day for each task in review on its named reviewer. A second reviewer adds no load.
- **Privacy:** the browser keeps a random visitor id in local storage and sends it to the server, which passes it to the gateway with model calls.
- **Data:** five people, twelve tasks and two earlier bugs, written in `data.py`. 
- **Tests:** pytest covers the rules and parts of the API.
