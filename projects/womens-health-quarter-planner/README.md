# Women's Health Quarter Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://womens-health-quarter-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering leader for women's health features has promised more launches than the quarter
can hold. This app plays the quarter forward week by week, shows what each launch really waits
for, and finds the few changes that help most members.

**Live demo: [womens-health-quarter-planner-demo.tanglement.dev](https://womens-health-quarter-planner-demo.tanglement.dev)**

All launches, teams, betas and numbers are invented.

![The quarter week by week, with the launches that miss it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/womens-health-quarter-planner/docs/screenshot.png)

## Try it

1. Read the first line: 6 launches promised, 2 will ship. Added up, launches wait 17 weeks for Clinical review and 3 for engineers.
2. Under **What do you decide?** press **Try it** to move 2 engineers to Life Stages. No launch ships sooner, and members helped a month fall from 31,000 to 0.
3. Press **Find the best plan**. It stops one launch, narrows the wording of another and puts a third first in line. Now 5 of 6 ship and 95,750 members are helped a month. Press **Use this plan**.
4. Under **Then something happens**, press the button that starts with **Regulatory calls**. The plan drops to 3 launches. Press **Check and repair the plan**: it keeps two decisions, changes one, and gets back to 4 launches. Press **Use this plan**.
5. Press **Write the decision note** for a text to the partner teams, with the dates under it.

## What it does

| Part | What it does |
|---|---|
| Week grid | One row per launch: build, review, waiting, agency and release weeks |
| What do you decide? | Tries one change, or searches for the best plan and says what is lost without each step |
| Then something happens | Up to three events that can hit a plan after it is made |
| Launch detail | What would move this launch and its beta result. Its wording, work left and must-ship mark can be edited |
| What the quarter has to work with | Review hours, length of the quarter, teams and agent pilots, open to edit |
| Use my own quarter | Paste launches, teams and review desks from a spreadsheet. Errors name the line |

## How the AI is kept honest

- **The model does not plan.** Dates, totals and advice come from code. The model only words the decision note.
- **Code checks a draft before you see it.** It refuses figures, medical claims and promises. It also refuses a draft that leaves out a stopped or late launch, or says that one ships. It works from word lists, so unusual phrasing can pass.
- **The reader knows who wrote it.** The note says whether a model or fixed rules wrote it, and why a draft was refused.
- **Coding agents must earn their place.** In the plan they speed up ordinary code, not health logic. A team whose pilot raised failed changes by more than 1 point may not use them. The pilot numbers are typed in, not measured by the app.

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
| Model | Optional: a gateway that answers `/v1/chat/completions` without a key |
| Tests | Vitest, pytest |

## Run it

Needs Docker.

```bash
docker build -t womens-health-quarter-planner .
docker run -p 8080:8080 womens-health-quarter-planner
```

Then open `http://localhost:8080`. To connect a model, set `LLM_GATEWAY_URL` with `docker run -e`, and `LLM_MODEL` if it needs a name.

## Technical details

- **Planner:** it runs in the browser. Each week, teams and desks serve launches in list order, one step at a time.
- **Search:** it tries the allowed plans of up to 3 changes, 3,573 for the sample. Long lists get a partial search, and the screen says so. A repair keeps earlier decisions only between equal plans.
- **Ranking:** must-ship launches first, then members helped by launches inside the quarter.
- **Members helped:** reach times lift. The lift comes from the beta, with Newcombe's 95% interval. A flat beta counts as nothing. An unclear or missing one counts at half.
- **Wording check:** a word list for finding or treating a condition, or contraception. A ruling by Regulatory replaces it.
- **Privacy:** the plan stays in the visitor's browser. Only the note sends launch and team names, decisions and reasons to the server, and to the model if one is connected. The server stores nothing.
- **Limits:** 20 launches, 8 teams, 60 weeks. The model gets 20 seconds and at most 60 calls an hour, then fixed rules write the note. Rules such as 20 weeks at the agency are assumptions, shown on the page.
- **Tests:** small quarters worked out by hand, a published example for the interval, and broken and false model answers.
- **Not included:** sign-in, shared plans, links to a tracker, and reviews that start before the build is done.
