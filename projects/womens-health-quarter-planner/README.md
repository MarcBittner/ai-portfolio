# Women's Health Quarter Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://womens-health-quarter-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering leader for women's health features has promised more launches than the quarter
can hold. The usual answer is more engineers or more AI. This app plays the quarter forward week
by week, shows what each launch really waits for, and finds the few changes that help most members.

**Live demo: [womens-health-quarter-planner-demo.tanglement.dev](https://womens-health-quarter-planner-demo.tanglement.dev)**

All launches, teams, betas and numbers are invented.

![The quarter week by week, with the launches that miss it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/womens-health-quarter-planner/docs/screenshot.png)

## Try it

1. Read the first line: 6 launches promised, 2 will ship. One of the two shows no gain in its beta. Work waits 17 weeks for Clinical review and 3 for engineers.
2. Under **What do you decide?** press **Try it** to move 2 engineers to Life Stages. No launch ships sooner, and members helped a month fall from 31,000 to 0.
3. Press **Find the best plan**. It stops one launch, narrows the wording of another and puts a third first in line. Now 5 of 6 ship and 95,750 members are helped. Press **Use this plan**.
4. Press **Regulatory calls Hormonal contraception view medical**. The plan drops to 3 launches. Press **Check and repair the plan**: it keeps two decisions, changes one, and gets back to 4 launches. Press **Use this plan**.
5. Press **Write the decision note** for a text to the partner teams, with the dates under it.

## What it does

| Part | What it does |
|---|---|
| Week grid | One row per launch: build, review, waiting, agency and release weeks, with the end of the quarter marked |
| What do you decide? | Tries one change, or searches for the best plan and says what is lost without each step |
| Then something happens | Three events that can hit a plan after it is made |
| Launch detail | What would move this launch, its beta result, its wording and its work left. All can be edited |
| What the quarter has to work with | Review hours, teams and agent pilots. All can be edited |
| Use my own quarter | Paste launches, teams and review desks from a spreadsheet. Errors name the line and the column |

## How the AI is kept honest

- **The model never plans.** Dates, totals and advice come from code. The model only writes the paragraph in the decision note.
- **Code reads every draft.** It refuses a draft with a figure of its own, a medical claim or a promise. It also refuses one that leaves out a stopped or late launch, or says that such a launch ships.
- **The reader knows who wrote it.** The note says whether a model or fixed rules wrote it, and why a draft was refused.
- **Coding agents must earn their place.** They speed up ordinary code only, never health logic. A team whose pilot raised failed changes by more than 1 point may not use them.

![The best plan, with the reason for each change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/womens-health-quarter-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  I[Sample or pasted rows] --> P[Week by week planner]
  W[Wording check] --> P
  E[Beta check] --> P
  P --> G[Week grid and launch detail]
  P --> A[Plan search and repair]
  A --> N[Decision note]
  N -->|facts| F[FastAPI]
  F -->|optional| M[Language model]
  F --> C[Draft check or fixed rules] --> N
```

## Stack

| Layer | Choice |
|---|---|
| Planner and screens | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, httpx |
| Model | Any OpenAI-compatible endpoint in `LLM_GATEWAY_URL`, optional |
| Tests | Vitest, pytest |

## Run it

Needs Docker.

```bash
docker build -t womens-health-quarter-planner .
docker run -p 8080:8080 womens-health-quarter-planner
```

Then open `http://localhost:8080`. Add `-e LLM_GATEWAY_URL=...` to connect a model, and `-e LLM_MODEL=...` if it needs a name.

## Technical details

- **Planner:** it runs in the browser. Each week, teams and review desks give their hours to launches in list order. A launch takes one step at a time.
- **Search:** it tries every allowed plan of up to 3 changes, 3,104 for the sample. For long lists it keeps the 12 best partial plans per step, and the screen says that a better one may exist.
- **Ranking:** must-ship launches first, then members helped by launches inside the quarter.
- **Members helped:** reach times lift. The lift comes from the beta, with Newcombe's 95% interval. A flat beta counts as nothing. An unclear or missing one counts at half.
- **Wording check:** a word list that looks for finding or treating a condition, or for contraception. It is a first reading. A ruling by Regulatory replaces it.
- **Privacy:** the plan stays in the visitor's browser. Only the note sends launch and team names, decisions and reasons to the server, and to the model if one is connected. The server stores nothing.
- **Limits:** 20 launches, 8 teams, 60 weeks. The model is asked at most 60 times an hour, then fixed rules write the note.
- **Tests:** the planner is tested against small quarters worked out by hand, the interval against a published example, and the note against broken and false model answers.
- **Not included:** sign-in, shared plans, links to a tracker, and reviews that start before the build is done.
