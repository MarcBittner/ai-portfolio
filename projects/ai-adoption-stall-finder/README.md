# AI Adoption Stall Finder

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-adoption-stall-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A company buys AI tools, and in many teams few people use them. The usual answer is another training session.
This app shows whoever leads the rollout where use has stalled, what is really in the way, and which fixes fit
in one quarter.

**Live demo: [ai-adoption-stall-finder-demo.tanglement.dev](https://ai-adoption-stall-finder-demo.tanglement.dev)**

The company, its sites and all figures are invented.

![Ten groups, the first broken link in each, and the workshops to hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-adoption-stall-finder/docs/screenshot.png)

## Try it

1. Open **Monday review**. AI use needs a fix in 7 of 10 groups, and training is the right first step in 1. Of 4 booked workshops, 3 are marked **Hold**.
2. **Eastmere Engineering** is open on the right. Press **Check idea** with *Run a hands-on workshop* selected. The answer is "Do not book it": 44 of 58 licensed people already passed the check, and no tool is approved for their controlled data.
3. Press **Assume this is fixed**. The data rule changes to *Assumed*, and the next break appears: the group has no champion.
4. Press **Draft note** for a message to the site leader. The screen says whether a model or fixed rules wrote it.
5. Open **Quarter plan**. Six groups fit in 52 of 60 hours. The shop floor does not. Press **Insist on it** and the plan shows the price: 12.9 hours a week less than the best plan.

## Screens

| Screen | What it does |
|---|---|
| Monday review | Every group against six links, with the evidence, the first fix and a check for your own ideas |
| Quarter plan | Picks groups within your hours, travel days and weeks, and says why the others wait |
| Return | Hours that were timed, hours only claimed, idle licences and cost per weekly user |
| Your files | Four CSV files to edit, paste or choose. Errors name the file, row and column |

## Why it is built this way

- **The first break decides.** The links are data rule, access, skill, real task, time saved and backing, in that order. A manager's push does not help people who may not use the tool.
- **Training has to prove it is the cause.** Where few people are trained, the app compares weekly use by those who passed the check and those who did not. If the gap is under 10 points, training is ruled out.
- **What people do overrules what the list says.** A group marked as open data is still flagged when at least three people, and a quarter of those who tried the tool, had prompts blocked in the last four weeks.
- **Hours count only when timed.** A task needs five timed runs, and time spent checking is taken off. A task that takes longer with AI is subtracted.
- **The model writes, code checks.** A draft with a figure that is not in the data, no clear request, or training where training is not the cause is thrown away. The fixed text takes over and the screen gives the reason.

![One group: the evidence for each link and the first fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-adoption-stall-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screens: files and choices stay here] -->|files, assumptions, limits| A[FastAPI]
  A --> L[loader.py: reads and checks CSV]
  L --> R[rules.py: six links per group]
  R --> P[plan.py: best fit for the quarter]
  R --> N[note.py: draft and check]
  N -.->|optional| M[OpenAI-compatible model]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screens | TypeScript, React 18, Vite |
| Data | CSV files in memory, no database |
| AI | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
cd projects/ai-adoption-stall-finder
docker build -t ai-adoption-stall-finder .
docker run -p 8080:8080 ai-adoption-stall-finder
```

Then open `http://localhost:8080`. Add `-e LLM_GATEWAY_URL=...` to connect a model.

## Technical details

- **Privacy:** the server keeps no files. They stay in the browser tab and travel with each request, so visitors cannot affect each other and a restart loses nothing. Columns with names or addresses are refused. Groups under five people are not shown. The model gets group figures only.
- **Weekly use:** a person counts when active in three of the last four weeks. A group below its goal is stalled unless it gained five points in four weeks.
- **Plan:** an exact search over hours and travel days, then a calendar with one site visit a week. A group that overruns the quarter is dropped and the search runs again.
- **Limits:** the gain is a ceiling, not a forecast. It assumes the group reaches its goal and saves what similar users save today. The hours, days and weeks for each fix are fixed planning values in `plan.py`. The plan does not level your hours week by week.
- **Data limits:** up to 40 groups, 60,000 rows a file and 4 MB together. A habit needs four weeks of data, and a trend needs eight.
- **Tests:** the rules, the plan, the money and bad files are tested against small cases worked out by hand. Other tests cover a wrong draft and a model that is down.
- **Not included:** sign-in, saved history, or a direct link to a licence or training system.
