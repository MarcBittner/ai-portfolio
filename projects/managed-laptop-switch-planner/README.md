# Managed laptop switch planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://managed-laptop-switch-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company turns on device trust: staff sign in only from laptops that its MDM manages. The trouble is the morning after: people locked out, a payroll job that fails, and a help desk that sleeps in the
wrong time zone. This planner tells the head of IT who would be locked out, what to repair first, and which
team goes on which day.

**Live demo: [managed-laptop-switch-planner-demo.tanglement.dev](https://managed-laptop-switch-planner-demo.tanglement.dev)**

The company, its people and its laptops are invented.

![The switch planned team by team, with repairs and help desk hours](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-laptop-switch-planner/docs/screenshot.png)

## Try it

1. Read the dark box. Switched on for everyone on Monday, 26 people are locked out, and India has no help desk. One team a day ends on Tuesday of week 2 with 9 locked out, and a help desk that has time for each.
2. Press **The Europe help desk is out**. The yellow line names the teams that move. Engineering, the last one, slips to Wednesday.
3. In the Engineering list, press **Repaired** beside **Deploy job**. That frees two hours of repair time, and Engineering is back on Tuesday.
4. Press **The device sync has been dead for 8 days**. The page says to switch nobody. Counted from today, over a hundred people would look locked out, although no laptop has changed. Press **The sync is repaired** and the plan is back.
5. Press **Write the switch plan**. It lists the work, who to contact, when to switch back, and the accounts an auditor will ask about.

## What it does

| Part | What it does |
|---|---|
| Switched on for everyone on Monday | Counts who is locked out, and compares the tickets with the help desk hours in each region |
| The switch, team by team | A day for each team, its repairs, and who is still locked out on that day |
| Repair before the switch | Person by person: the reason, the work and the hours, with a button for repaired and one for an exception |
| When to switch back | The number of locked-out people each desk can serve on that day |
| Exceptions | The accounts you left outside the rule, for the auditor |
| Plan it for your own company | Reads your staff, device and sign-in exports as CSV |

## Why it is built this way

- **A silent list is not a silent laptop.** When no managed laptop has checked in for more than a day, the planner blames the sync and stops the switch. The limit: it misses a sync that fails for only some laptops.
- **Some accounts must work from the first minute.** People on call, jobs and emergency accounts are dealt with before their team switches. The limit: the people list must name them.
- **The help desk sets the pace.** A team may switch when each region's desk can serve the people still locked out. Whoever needs an update or a new laptop is dealt with before that day. The limit: the time per ticket is one average that you enter.
- **The order is searched, not guessed.** With up to seven teams after the first one, the planner tries each order. It keeps the one with most people in time, then the earliest end, then the fewest locked out. The limit: with more teams it uses one sorted order.
- **A colleague's laptop does not count.** A person is safe only with a healthy company laptop of their own. The limit: the device list must name the right owner.

![The plan stopped because the device list has ended](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/managed-laptop-switch-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Three CSV lists] --> I[io.ts: reads the lists, writes the plan]
  I --> E[engine.ts: who is locked out, repairs, order of teams]
  E --> P[React page]
  S[FastAPI] -->|built files| P
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/managed-laptop-switch-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn switchplan.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the lists you paste stay in this browser tab. The server only sends the page.
- **Repair times:** half an hour to enrol a laptop, two hours to move a job to an API token, one hour and three working days to send a laptop. The hours for a laptop in the post are booked three working days before the switch. These are house rules in `engine.ts`.
- **Limits:** 2,000 people, 4,000 devices, 60,000 sign-ins, 8 teams and three working weeks. One team switches per day.
- **Unknown accounts:** sign-ins from accounts that are not in the people list are left out, and the page names up to five.
- **Dates:** the age of a check-in is counted from the newest line in your lists, not from today's clock.
- **Not included:** a link to your sign-in system or MDM, public holidays, and end dates for exceptions. It changes no policy.
