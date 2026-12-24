# Edge Coverage Monday Plan

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://edge-coverage-monday-plan-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A box that reads cameras at a customer's site can answer every health check and still see nothing: the picture is
frozen, the clock is wrong, a new release stopped the model. This app reads a week of agent logs, finds those sites,
and plans on Monday morning who repairs what first, what gives way for it, and which customers need a message.

**Live demo: [edge-coverage-monday-plan-demo.tanglement.dev](https://edge-coverage-monday-plan-demo.tanglement.dev)**

The sites, customers, engineers and log lines are invented.

![48 sites, 11 of them up but not watching, and the week's plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-coverage-monday-plan/docs/screenshot.png)

## Try it

1. Read the first line: 47 of 48 sites are up, and 11 of them are not watching. Press a red site to see what its log says.
2. Press **See this week's plan**, then "Oldest ticket first". It loses 2,948 camera hours and breaks 3 promises. "Best order" loses 2,607 and breaks 2.
3. Set Nora to "away all week". The frozen picture now stays broken: the repair shows EU video, and nobody else in the EU can do it.
4. Press **Reset sample data**, then set **Put first** to "fewest camera hours lost". The plan saves 144 more camera hours and breaks one more promise.
5. Copy the message to the team, or the one to a customer whose promise is broken.

## What it does

| Part | What it does |
|---|---|
| What each site really does | Watching, up but not watching, down, or about to stop, with the log values behind it |
| Repairs | Sites grouped by the one repair that brings them back, with the camera hours lost a day |
| Who fixes what this week | The best order next to the oldest ticket first, for each engineer and half day |
| Why the best order | What each change of order saves or costs, and which planned work gives way |
| Your team and what it had planned | People, places, skills, days, and work with a date that stays |
| Read your own log | Paste lines or open a file, and get the same plan for your sites |

## Why it is built this way

- **Up is not the measure.** An hour counts as watched only if frames arrive, the picture changes, and the events reach the cloud or wait in a buffer with room. Whether the model sees the right things is not in the log.
- **Trouble that is still coming counts too.** A certificate with two days left and a buffer that fills by Tuesday get a start time, so they can be repaired before cameras are lost. Only certificates and buffers are foreseen.
- **Orders are tried out, not scored.** The search gives up to 8 repairs to people with the right skill, place and free days, and drops an order once it cannot win. Tests compare it with brute force on 4 repairs.
- **EU video stays in the EU.** A repair that needs a look at live pictures from an EU region goes only to someone you entered as working there. If nobody can, the page says so.
- **The price is shown.** The plan names the repair that waits longer and the planned work that gives way, in camera hours and days, not in money.

![The plan after the only edge engineer in the EU is away](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/edge-coverage-monday-plan/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> L[Log reader]
  L -->|hours really watched| F[Faults, grouped by repair]
  F --> P[Search over all orders]
  T[Team, planned work, promise] --> P
  P --> C[Comparison with ticket order]
  P --> N[Messages]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI |
| Search | NumPy counts the hours, the search drops losing orders early |
| Page | TypeScript, React 19, Vite |
| Tests | pytest with weeks worked out by hand, Vitest for the page's rules |

## Run it

Needs Docker, or Python 3.11 for the tests.

```bash
docker build -t edge-coverage-monday-plan .
docker run --rm -d -p 8080:8080 edge-coverage-monday-plan
curl --retry 10 --retry-all-errors http://localhost:8080/health
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
```

## Technical details

- **Promise:** the share of camera time watched over the week in the log and the planned week together.
- **Repair times:** fixed for each kind of fault. Change them in `faults.py`.
- **Not watching:** no change in the picture, a full buffer, or a clock more than 5 seconds off while no event is accepted. Below 80% of the wanted frames, the hour counts in part.
- **Limits:** 30,000 log lines in 10 MB, 400 sites, 31 days, 8 people. Of more repairs than 8, those that lose the most hours are planned.
- **Time:** a working day is 08:00 to 17:00 UTC, also for people in the US.
- **Large logs:** the server reads one log over 1 MB at a time; others wait.
- **Search:** it stops after 60,000 steps, and the page then says so.
- **Privacy:** the server keeps no log you send. The browser tab remembers your team and settings, not your log.
- **Not included:** a connection to a real fleet, travel, public holidays, new faults during the week.
