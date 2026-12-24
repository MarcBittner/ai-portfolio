# Exhibit Prototype Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://exhibit-prototype-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An interactive exhibit has a fixed opening date and several ideas nobody has built before. The
costly mistake is to learn that one does not work after the time for the fallback has run out.
This planner tells the technical lead which ideas to test, who tests them, and when each way back closes.

**Live demo: [exhibit-prototype-planner-demo.tanglement.dev](https://exhibit-prototype-planner-demo.tanglement.dev)**

All exhibits, people, prices and dates are invented.

![The plan: five unproven ideas, their tests and the day a route closes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exhibit-prototype-planner/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The plan opens on time in 100% of cases. Building every idea as drawn does so in 33%. **Hand tracking** closes first, on 25 January, and the page counts back from the opening to show it.
2. Press **Load the Hand tracking bench log**, then **Record result**. Only 103 of 120 runs were fast enough. The idea fails, the touch foil takes over, and the opening date holds. Press **Undo this**.
3. Under **Numbers behind Hand tracking**, set **Fallback lead days** to `42` and press Enter. The test no longer fits, so the call changes to **Carry both**, and the yellow box gives the reason. Press **Undo this**.
4. In **Who can run the tests**, tick **Freelance projection lead**. Two more ideas move to **Test first**, and the expected spend falls even with the day rate paid.

## What it does

| Part of the page | What it does |
|---|---|
| Ideas nobody has proven yet | Each idea with its call, its test and the day a route closes |
| Question panel | The reason for the call, the dates behind it, and the price of the other three calls |
| Record the bench test | Reads a pasted log and decides: works, fails or not settled |
| Next ten working days | Tests to start and routes that must start, with a brief to copy |
| Who can run the tests | Skills, rates and free days, and what one more person would save |
| Known work that sets the dates | Lead and work days of the parts with no open question |
| Plan your own project | Two sheets to edit in a spreadsheet and paste back |

## Why it is built this way

- **The last day is calculated.** The planner counts back from the opening through every part that waits. Lead time runs in calendar days, hands-on time in working days. A later part that is still undecided gets its longer route. The limit: lead times are taken to hold, so add your own slack.
- **All four calls are priced against the whole project.** Test first, build as drawn, carry both, or take the fallback. Every combination is compared, because a day spent testing one idea is not there for another. The limit: the odds and the worth of an idea are your estimates.
- **Failure has its real price.** An untested idea fails only when the finished part is tried. The planner orders the fallback that day and counts how late the doors open. The limit: a late day has one flat price.
- **A few good runs are not proof.** To believe that 95 in 100 runs work, it wants 45 clean ones. A run with no reading counts as a miss, and no log under 10 runs can fail an idea. In between, it asks for more runs and checks whether those days still fit. The limit: each verdict allows a 10% chance of being wrong, and looking often adds to that.
- **You can overrule it.** Choose another call and the plan is built around it. The page still shows what the other calls would cost. The limit: a test that cannot finish in time is dropped.

![A failed bench test and the plan that follows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exhibit-prototype-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[Sample or pasted sheets] --> K[Sheet checks] --> P[Project in the browser]
  L[Bench log] --> J[Pass, fail or not settled] --> P
  P --> D[Last days, counted back] --> C[Compare every combination of calls]
  T[Who can test what, and when] --> C
  C --> V[Calls, reasons and brief]
  F[FastAPI] -->|built files| P
```

## Stack

| Layer | Choice |
|---|---|
| Page and planner | TypeScript, React 18, built with Vite |
| Server | Python 3.11, FastAPI: the built files and `/health` |
| Storage | The browser's local storage |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t exhibit-prototype-planner .
docker run -p 8080:8080 exhibit-prototype-planner
# open http://localhost:8080
```

## Technical details

- **Privacy:** projects and logs stay in the visitor's browser. The server has no route that takes data, so visitors cannot see or change each other's plan.
- **Tests:** last days, prices and verdicts are checked against sums worked out by hand. The solver is also compared with a plain search of every order on 40 random projects.
- **Limits:** up to 40 parts, 8 open questions and 8 people. The chances are treated as independent. A test is taken to give the right answer.
- **Not included:** build days are not shared out between people, only test days are. There is no sign-in, no shared project and no link to a scheduling tool.
