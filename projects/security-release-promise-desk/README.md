# Security Release Promise Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-release-promise-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineering manager runs two security teams, one for secrets and one for certificates, and has
promised dates to customers. This app shows on Monday which promises will be late, what they really
wait for, and the smallest change that keeps them.

**Live demo: [security-release-promise-desk-demo.tanglement.dev](https://security-release-promise-desk-demo.tanglement.dev)**

All customers, teams, work and dates are invented.

![Seven promises on a timeline, three of them late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-release-promise-desk/docs/screenshot.png)

## Try it

1. Read the first line: 3 of 7 promises will be late, and 1 of them cannot move. All three wait for one person, the **Certs lead**. **Regional bank** is open on the right. Putting its work first, or giving it to somebody else, does not save the date.
2. Press **Find the smallest change**. Under **Keeps the most**, one on-call swap and three days of coaching keep all 7. Each step names what is late without it. Press **Use this plan**.
3. Under **Then something happens**, press **Log the outage**. Six minutes use up the error budget of secret reads, and the promise to **Payments company** slips to 8 Feb.
4. Press **Find the smallest change** again. Nothing helps, and the app says so. In the panel on the right press **They agreed to 8 Feb**. All 7 promises hold again.
5. Press **Write the Monday note** for the decisions, the dates, whom to call and what to watch.

To see a trade-off, press **Reset sample data**, change the 25% for security and reliability to 30, and press **Search with these limits**. Two pieces of unpromised work are stopped. At 35 a promise has to go too.

## What it does

| Part | What it does |
|---|---|
| Timeline | One row per piece of work: writing, approval, waiting, release and import days |
| Detail panel | What a promise waits for, and the obvious fixes tried one at a time |
| The smallest change | Up to three plans, with the price of each step and what moves |
| Then something happens | Logs an outage or marks somebody as out, then plays the plan again |
| Who carries it | Work in hand against days left, and who is the only approver for an area |
| Use my own plan | Three CSV boxes to edit, paste into or fill from a file. Errors name the line |

## Why it is built this way

- **Merged is not delivered.** Cloud customers get work the day it merges. Self-hosted customers wait for the next release, which only takes work that has run in the cloud for five days. Air-gapped customers then need days to import it. The app works the last merge day back from the promised date.
- **Approval is a queue.** Nobody may approve their own code. People who are on call, away or busy cannot approve either. So a single approver shows up as the reason.
- **The error budget is a rule.** Each service has a target over 28 days. When outages use it up, only security and reliability work may merge until the outage is 28 days old. No plan gets round that.
- **The order of values is fixed.** First dates that cannot move, then the share for security and reliability, then the number of promises kept, then the cost of the change. Security work and dates that cannot move are never stopped.
- **It says when there is no answer.** If no change helps, it gives the date to offer the customer.

![The smallest change, with the reason for each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-release-promise-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI: page and /health] --> B[React app in the browser]
  C[Three CSV boxes] --> P[Checks: intake.ts] --> B
  B --> S[Day-by-day plan: simulate.ts]
  B -->|web worker| A[Search: advise.ts]
  A --> S
  S --> N[Reasons and note: words.ts]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Search | A web worker |
| Server | Python 3.11, FastAPI, serving the built files |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
docker build -t security-release-promise-desk .
docker run -p 8080:8080 security-release-promise-desk
```

```bash
(cd web && npm ci && npm test && npm run build)
pip install -e ".[dev]"
pytest -q
python -m uvicorn promisedesk.main:app --port 8080
```

## Technical details

- **Privacy:** the plan stays in the browser's local storage. The server never receives it, so visitors do not see each other's changes.
- **Search:** it tries every single change and every pair, then builds on the best plans up to five changes. Plans with more than 120 possible changes use the best 120 for pairs. Beyond pairs the search is not exhaustive.
- **Limits:** 40 people, 80 pieces of work, 70 working days. One person does one thing a day. On-call people do no planned work. Estimates are taken as given.
- **Data:** one invented plan for Monday 11 January 2027. All day counts are working days.
- **Tests:** small plans worked out by hand, broken input, and the steps of "Try it" on the sample.
- **Not included:** a link to an issue tracker or on-call tool, sharing a plan between people, and part-time days.
