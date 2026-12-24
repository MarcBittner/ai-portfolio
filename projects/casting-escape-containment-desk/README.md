# Casting escape containment desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://casting-escape-containment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A customer finds a hidden defect in a cast turbine blade that your X-ray had passed. Which other
blades are suspect, which have already shipped, and what may still leave on Monday? This desk is for
the head of quality at a foundry. It answers from the batch and inspection records, and plans the few hours of re-inspection.

**Live demo: [casting-escape-containment-desk-demo.tanglement.dev](https://casting-escape-containment-desk-demo.tanglement.dev)**

All blades, customers and orders are invented.

![The desk after a customer reports a defect, with every blade sorted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/casting-escape-containment-desk/docs/screenshot.png)

## Try it

1. Read the top. Blade 204-3 came back with shrinkage. 28 blades are free, 32 are on hold, 23 have shipped and are suspect. 2 of 4 orders can leave.
2. Press **Record results: 14 pass, 0 fail**. The clean blades show when the furnace drift ended. All 4 orders can leave, and the customer notices shrink to 15 blades. To see a failure, click a serial first.
3. Press **Release** on SO-501. Then press **Log failed check** for XR-2. Its last 32 accepts are void, two causes open again, and blades you just released are on a customer notice. 1 of 3 open orders can leave.
4. Set **Hours left** to 3, press Enter, then press **Record results: 5 pass, 0 fail**. All three can leave again.
5. Press **Containment record** for the holds, the reasons and a notice for each customer. **Download** saves it.

## What it does

| Part | What it does |
|---|---|
| Top | The defect, the three piles, and what a hold on the alloy heat alone would miss. Change **Defect found by the lab** and the causes and stations change with it |
| Every blade | One square per blade, by furnace run. Click one for the reason and its inspections |
| Monday's orders | Needs, free blades and late cost. **Release** refuses an order that is short |
| Where to spend the inspection hours | The best blades to inspect, and what more hours would buy |
| Can the inspections be believed? | What each station has proven, and its checks |
| What could have caused it | Each shared batch, open or ruled out, with the numbers |
| Your data | Six CSV tables to edit, paste or open |

## Why it is built this way

- **An inspection has to earn its vote.** A station can clear a suspect blade only after showing 90% detection at 95% confidence. 29 of 29 known defects is enough. The escape itself counts as a miss, and 29 of 30 is not.
- **A failed check reaches back.** Every accept since the station's last passed check is void. A later pass does not bring them back.
- **A cause is ruled out by numbers.** If a bad batch shows the defect in 1 blade in 4, enough clean blades make "this batch is bad" too unlikely. You set both limits. A second defect keeps the batch open.
- **A furnace drifts, a batch does not.** For the furnace, the desk works out from the failed run, both ways, until clean blades exclude a longer drift.
- **The plan compares goals.** It weighs clearing blades one at a time against ruling out causes, first by late cost, then by blades on notice. In the sample, one at a time costs $22,000 more.

![After a failed station check, with released blades back under suspicion](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/casting-escape-containment-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  D[Six CSV tables] --> C[Checks by line]
  C --> E[Containment rules]
  E --> P[Inspection planner]
  E --> S[React screen]
  P --> S
  S -->|results, checks, releases| E
  S --> R[Containment record]
  F[FastAPI] -->|built files, /health| S
```

## Stack

| Layer | Choice |
|---|---|
| Rules and screen | TypeScript, React 18, Vite. Everything runs in the browser |
| Server | Python 3.11, FastAPI. It serves the built files and `/health` |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker.

```bash
docker build -t casting-escape-containment-desk .
docker run -p 8080:8080 casting-escape-containment-desk
```

Then open `http://localhost:8080`.

## Technical details

- **Privacy:** your tables are never sent to the server. They stay in the browser tab's session storage until you close the tab or press **Reset sample data**.
- **Input limits:** 2,000 blades, 10,000 inspections and 12 open orders. A mistake is named by table and line, and nothing is loaded until all are fixed.
- **Method:** detection is a one-sided Clopper-Pearson lower bound. A batch is ruled out when the chance that it would look this clean is at or below the limit. An inspection done before a step cannot clear a defect from that step.
- **Simplified:** one defect at a time. Blades in a batch are treated as independent. The planner assumes its blades pass, ships whole orders only, and compares at most six ways to close a cause.
- **Taking a cause off by hand** is possible. The record marks it as a judgement.
- **Tests:** worked by hand, such as ten clean blades being enough and nine not, plus the whole walk above.
- **Not included:** sign-in, links to plant systems, sending the notices. It does not replace your quality procedure or customer agreements.
