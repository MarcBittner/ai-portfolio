# College security promise desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://college-security-promise-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

One security team works for several colleges. When an incident at one of them takes the week, promises to the others are at risk. This app
says which dates still hold, which may move, whom to call, and what to do when a college says no.

**Live demo: [college-security-promise-desk-demo.tanglement.dev](https://college-security-promise-desk-demo.tanglement.dev)**

All colleges, people, contracts and hours are invented.

![The verdict, the calls to make and the hours of each person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/college-security-promise-desk/docs/screenshot.png)

## Try it

1. Read the top. **Every promise holds if 2 colleges accept a new date and 1 approves more hours.** Below it: if nobody decides, 5 of 26 dates break.
2. On the Elmhollow card, press **They said no**. Now one promise breaks: the exercise is done four working days late, and no other set of moves saves it.
3. Under **Other ways out**, press **Compare**. Outside help costs $6,960 and no date breaks or moves. 19 extra hours from the team do the same.
4. In the row **Buy outside help**, press **Use this**, then **See what changed**. No date moves now. One college still has to approve more hours after its incident.
5. Under **Can we promise this?**, press **Check**. The answer is no for the wanted Friday and yes a week later, but the contract does not cover the work.

## What it does

| Part | What it does |
|---|---|
| Settle with the colleges | One card per call: a date to move, hours to approve, or a date that will be missed. Each has a message to copy |
| Who is overloaded | Each person's shortage if nobody decides, and the planned hours for four weeks |
| Every promise, and who keeps it | The work, college by college. Fix a person, hold a date, or stop the work, and the plan is made again |
| Other ways out | The team alone, outside help, or extra hours, side by side |
| Can we promise this? | Checks a new request against people, dates and contract. **Add to the plan** puts it in |
| Take it to the Monday meeting | A note and a CSV file to download |
| Use your own numbers | Paste or load three tables, then press **Plan these numbers** |

## Why it is built this way

- **The order of rules is fixed.** Incidents come first, then legal dates, then contract dates. Each rule is solved to its best value and held there before the next, so a contract date cannot push out a legal one. On large tables that is the best found in time.
- **A date moves only if notice is still possible.** The contract's notice period decides. Choose **Ask as a favour** to plan with a later date all the same.
- **Handing work over is not free.** A new person needs handover hours, and may have to wait for an account. Name who made a fix, and the retest goes to someone else.
- **The shortage is a proof, not a feeling.** The app finds the group of people and work where hours are missing. It leaves handovers out, so the real gap can be larger.
- **Unpaid work is visible.** The app shows the day bought hours run out. If a college refuses more, its contract work is cut to fit. Incident and legal work goes on, and the app shows what you carry.

![A refusal, and the ways out compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/college-security-promise-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React screen] -->|tables and answers| A[FastAPI: main.py]
  A --> T[tables.py: reads and checks]
  T --> C[choose.py: who, when, which date gives way]
  C --> D[days.py: day by day check]
  C --> P[apart.py: solver in its own process]
  C --> E[explain.py: shortage, calls, money]
  C --> N[answer.py: can we promise this]
  E --> O[note.py: note and CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Planning | SciPy's integer solver, NetworkX for the shortage |
| Screen | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t college-security-promise-desk .
docker run -p 8080:8080 college-security-promise-desk
```

## Technical details

- **Privacy:** the server keeps nothing you enter. Each request carries the tables and the answers. Your browser tab keeps them until you close it or press **Reset sample data**.
- **Limits:** 25 people, 30 colleges, 70 pieces of work, four weeks. Large tables can reach the time limit of 12 seconds or the memory limit of 90 MB. The screen then says that a better plan may exist. The solver runs in its own process, so the server stays up. Plans are solved one at a time.
- **Tests:** cases worked out by hand, and 60 random small plans compared with trying every combination.
- **Simplified:** one person does each piece of work. Hours spread evenly over five working days, and holidays are not known. A moved date must still fit in the four weeks.
- **Sample:** it starts on the coming Monday, or today if today is a Monday.
- **No AI model:** every sentence comes from the rules.
- **Not included:** sign-in, and links to ticket, scanner or time systems.
