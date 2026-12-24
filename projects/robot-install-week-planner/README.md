# Robot install week planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://robot-install-week-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A robot install is stuck at a customer's plant. The lead of the field engineers must send somebody, and whoever goes leaves another customer waiting. This page works out who should go, who steps in behind them, and which site needs a phone call before anyone travels.

**Live demo: [robot-install-week-planner-demo.tanglement.dev](https://robot-install-week-planner-demo.tanglement.dev)**

The team, the customers and the prices are invented.

![A stuck palletizing cell, who can take it, and what the choice does to the other jobs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-install-week-planner/docs/screenshot.png)

## Try it

1. The page opens on **FRE-12**, a palletizing cell on day six of a four-day install. The plan sends Priya, and Jo takes over her welding cell. Marcus, who is there now, cannot finish it: the fault needs PLC level 3 and he has 1.
2. In the row of Elena press **Look at** Elena. She can do it with your coaching, but ends a day late. Four other jobs change hands, and the two weeks cost $13,800 more.
3. Under **The team**, in the row of Jo, press the first **M** and the first **T** under **Days off**. A blue strip at the top says what moved. Marcus now takes the welding cell. It and the nut roaster install each end a day late.
4. Press **Reset sample data**. Under **Sites** open **ONT-03** and change the air pressure from 72 to 92. The site is ready three days sooner, the cell is on time, and the two weeks cost $6,000 less.
5. Press **Write the notes for this plan**. You get a note for each engineer and for each customer to call.

## What it does

| Part | What it does |
|---|---|
| Decide about | Ranks who can take one job, and says why the others are out |
| Two weeks on the board | Work, travel, late jobs and days off for each engineer |
| What changes, and why | The cost of leaving a job with the engineer who was booked |
| Sites to call before anyone travels | Failing site checks, the promised date and what an earlier fix is worth |
| Sites | Readings, due dates and who takes a job, open to edit |
| The team | Skill levels, recent hours and days off, open to edit |
| What else would help | Tries site fixes, more of your time and training steps, one at a time |
| Use your own data | Your team and jobs as two tables, pasted from a spreadsheet |

## Why it is built this way

- **The whole team is planned at once.** The solver compares the ways to split up to ten jobs over up to eight people and returns the cheapest. A test compares it with trying every split on 25 small random teams.
- **A site has to earn the trip.** Air pressure, 24 V load, payload at full reach, I/O tests, guarding and parts are compared with a limit. A failing site gets an engineer the day after its promised fix; without a date, none. The readings are typed in.
- **Your own time is a limit too.** Driving there yourself and coaching from a distance draw on the same hours, 20 in two weeks at the start. Somebody one level short can work with your coaching, but takes half as long again. A safety sign-off cannot be coached.
- **Tired people keep free days.** Over 50 hours a week means one free day in the ten, over 60 means two. Nights away have a cap. These are house rules for the demo, not law.
- **Each reason is a second calculation.** To explain a change, the app puts the booked engineer back and solves again.

![Elena sent instead: the jobs that change hands and what each one costs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/robot-install-week-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page in the browser, holds your edits] -->|team, jobs, choice| A[FastAPI]
  T[Pasted tables] --> P[Row checks] --> B
  A --> C[Site checks and skill fit]
  C --> R[Runs of jobs for each person]
  R --> S[Cheapest split over the team]
  S --> X[Reasons, calls, notes] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Planner | Plain Python: dynamic programming over sets of jobs |
| Page | JavaScript, HTML and CSS without a build step |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn installweek.main:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** the server keeps nothing. Your team and jobs travel with each request and live in the browser tab.
- **Time:** the plan runs in half days over ten working days. Up to 60 road miles is a commute, up to 300 is half a day of travel, more is a day.
- **Cost:** late days at each job's rate, plus trips, changed bookings and your hours. A job without anyone counts as done on day 15.
- **Limits:** one engineer per job and at most five jobs each. Pairs and weekend work are not modelled.
- **Tests:** hand-worked cases for travel, coaching, handover, readiness and free days, plus bad input to the API.
- **Not included:** sign-in and calendar links. Notes are not sent.
