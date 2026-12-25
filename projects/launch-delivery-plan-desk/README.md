# Launch delivery plan desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://launch-delivery-plan-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The person running a customer rollout has to say each week whether launch is still on
track, and why. This desk turns a list of milestones and weekly updates into a schedule,
a list of risks, the decisions needed and a confidence score.

**Live demo: [launch-delivery-plan-desk.demo.tanglement.ai](https://launch-delivery-plan-desk.demo.tanglement.ai)**

The bank, the programme and its people are invented.

![A delivery review with a low confidence score and its risks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-delivery-plan-desk/docs/main.webp)

## Try it

1. Press **1. Build the plan: bank voice assistant (Spanish)**. Eight milestones get start and end weeks, the critical path is marked and launch lands in week 16.
2. Press **2. Review week 6: health, risks, launch confidence**. Confidence is 24 out of 100 and launch is forecast for week 20.
3. Press **3. Customer review in Spanish**. The same figures appear with Spanish headings.
4. Press **4. Same programme, on track**. The score is 100 and reads "go".
5. Press **5. A plan that cannot be committed**. A missing owner, a missing measure, an unknown dependency and a loop are listed by line.

## What it does

| Part | What it does |
|---|---|
| Scoping table | Editable rows of milestone, owner, weeks, dependencies and success measure |
| Weekly updates | Percent done, blocked or not and a note, for a chosen week |
| Delivery review | Health per milestone, forecast launch week, risks, decisions, score and two summaries |

## Why it is built this way

- **Listed gaps stop the review.** A missing owner or success measure, an unknown dependency or a loop stops it. The limit: an empty table is accepted and scores 100.
- **The score shows its deductions.** Red, amber, blockers, missing updates for started milestones and weeks of launch slip each take points off and are listed. The limit: the weights are fixed choices in the code, and the score stops at zero.
- **Health comes from progress and dependencies.** Blocked or 25 points behind is red. 10 points behind, or waiting on a slipping milestone, is amber. The limit: a milestone typed at 100 is done.
- **The review uses rules, with no model.** The same table, updates and week give the same review. The limit: the Spanish summary translates its frame, while risk and decision sentences stay in English.

![A plan refused with each problem listed by line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-delivery-plan-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One web page] --> A[FastAPI app]
  A --> P[Table reader and scheduler]
  P --> R[Review rules]
  U[Weekly updates] --> R
  R --> S[Summaries in two languages]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with no build step |
| Logic | Python |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
./run.sh setup
./run.sh test
./run.sh serve     # http://127.0.0.1:8031
```

## Technical details

- **Schedule:** a milestone starts when the last one it waits on ends.
- **Expected progress:** it rises in a straight line from a milestone's start week to its end week.
- **Forecast:** work already begun is projected at the observed pace, with a floor of a quarter of the planned pace. Work at zero percent keeps its planned length. Unfinished work also ends after the work it waits on.
- **Score bands:** 80 or more is "go", 55 to 79 is "go with conditions" and lower is "not ready".
- **Data:** nothing is stored. The sample programme is written in `data.py`.
- **Known fault:** one test still expects launch in week 15, while the sample plan gives 16, so the test step reports one failure.
