# Team Promise Checker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-promise-checker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A page for an engineering manager and a product manager who share one plan. It shows which promised
dates are at risk, whose queue is the reason, and which single change helps most without hiring.

**Live demo: [team-promise-checker-demo.tanglement.dev](https://team-promise-checker-demo.tanglement.dev)**

The team, its projects and its past tasks are invented.

![Three promises with their chances, and the changes ranked by what they save](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-promise-checker/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The headline says that 2 of 3 promises are at risk.
2. Press **See what you could change** and look at the first change on the list: put the licence project, last in the order, first. Press **Make this change**. The chance for the MCP project goes from 1% to 75%, because its licence check waits for the licence rules.
3. Press **Make this change** on the new first line, which leaves out an optional feature. All 3 promises are now likely to hold.
4. Scroll to **Write it down** and press **Copy the text**. It lists the changes, the dates and what they cost.
5. Open **People, support work and leave** and set **Days away** for Ira to 10. The MCP date breaks again, at 5%, and the list has new changes.

## What it does

| Part | What it shows |
|---|---|
| Promises | The chance of each date, the likely end, and the person whose work or queue the end waits for |
| What you could change today | New order, stopped project, task moved forward, optional task left out, support handed over, one person teaching another |
| Who does what, week by week | One plan with typical slips, and the chain of tasks behind the end of a project |
| Write it down | The text for the team and for whoever was told the dates |
| The plan behind it, or your own | Edit dates, leave, support and estimates, or paste a team as JSON |

## Why it is built this way

- **The queue behind one person counts, not only the order of the tasks.** A task can be ready and still wait because the only person with the skill is busy. The path on the page runs through both kinds of waiting. Limit: a task has one owner, and nobody works on two tasks at once.
- **Slips come from the team's own past.** Each run gives each open task the slip of one finished task, picked at random. Limit: estimates and past tasks must be in days of work without meetings and support, which the page adds itself, and slips are independent, so one cause that delays all tasks is not covered.
- **Two plans are compared under the same luck.** A task has the same slip in run 12 of each plan, so a difference comes from the change and not from the dice. Limit: with 500 runs, a chance near 50% can still be off by about 4.5 points.
- **Each change shows what it costs.** Stopping a project shows the promise it breaks, and support work is handed over, never deleted. Limit: the page counts days and dates, not trust or tiredness.
- **Teaching has a price.** Both people lose 3 days, and the learner then needs half as long again. Both numbers are assumptions in `engine.ts`.

![Week by week, with the chain of tasks one person holds up](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-promise-checker/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI: built files only] --> B[Browser page]
  B --> W[Web worker]
  W --> S[engine.ts: play the plan day by day]
  S --> C[500 runs: chance of each date]
  C --> R[Try each change, rank the results]
  R --> B
  B --> L[(Browser storage)]
```

## Stack

| Layer | Choice |
|---|---|
| Calculation | TypeScript in a web worker, no libraries |
| Screen | React 18, Vite |
| Server | Python 3.11, FastAPI, static files and a health check |
| Tests | Vitest and pytest |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/team-promise-checker
cd web && npm ci && npm test && npm run build && cd ..
pip install -e ".[dev]"
pytest -q
uvicorn promisecheck.main:app --port 8080
```

## Technical details

- **Privacy:** the plan stays in the browser. The server has no address that takes one.
- **Order of work:** each day, the free person with the right skill and the fewest other skills takes the next ready task of the most important project.
- **Ranking:** most promises at or above the wanted chance first, then the best chance for the weakest promise. The page tries one change at a time, so a pair that only helps together can be missed.
- **Limits:** 25 people, 60 tasks, 8 projects, 130 working days ahead, at least 8 finished tasks as history. The sample takes about a second. A team at the limit took 13 seconds on a small machine.
- **Not included:** a connection to a ticket system, public holidays, part-time weeks, sign-in.
