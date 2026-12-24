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
wait for, and the smallest change it can find that keeps them.

**Live demo: [security-release-promise-desk-demo.tanglement.dev](https://security-release-promise-desk-demo.tanglement.dev)**

All customers, teams, work and dates are invented.

![Seven promises on a timeline, three of them late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-release-promise-desk/docs/screenshot.png)

## Try it

1. Read the first line: 3 of 7 promises will be late, and 1 of those dates cannot move. All three wait for one person, the **Certs lead**. **Obvious fixes** shows that putting the bank's work first, or giving it to somebody else, does not save it.
2. Press **Find the smallest change**. Under **Keeps the most**, one on-call swap and three days of coaching keep all 7. Press **Use this plan**.
3. Under **Then something happens**, press **Log the outage**. Six minutes use up the error budget of secret reads, and the promise to **Payments company** slips to 8 Feb.
4. Press **Find the smallest change** again. The app says nothing helps. Press **Show the date to offer**, then **They agreed to** 8 Feb. All 7 promises hold again.
5. Press **Write the Monday note**: decisions, dates, whom to call.

For a trade-off, press **Reset sample data**, change the 25% for security and reliability to 30, and press **Search with these limits**. Two pieces of unpromised work are stopped. At 35 it stops four, and at 40 a promise has to go too.

## What it does

| Part | What it does |
|---|---|
| Timeline | One row per piece of work: writing, approval, waiting, release and import days |
| Detail panel | What a promise waits for, and the obvious fixes tried one at a time |
| The smallest change | Up to three plans, with the price of each step and what moves |
| Then something happens | An outage or somebody out, then the plan played again |
| Who carries it | Work in hand against days left, and who alone may approve an area |
| Use my own plan | Three CSV boxes to edit, paste into or fill from a file |

## Why it is built this way

- **Merged is not delivered.** Cloud customers get work the day it merges. Self-hosted customers wait for a release, which takes work only after five days in the cloud. Air-gapped customers then need days to import it.
- **Approval is a queue.** The author never counts as an approver. People who are on call, away, coaching or approving something else are not free. Work entered with 0 approval days skips this.
- **The error budget is a rule.** When outages use up a service's budget, only security and reliability work may merge there until enough of them are 28 days old. No change in the search lifts that. Work with no service named is not held.
- **The order of values is fixed.** First dates that cannot move, then the share for security and reliability, then the number of promises kept, then the price of the change. The prices are set by hand and stand on the page. Security work and dates that cannot move are never stopped.
- **It says when it finds no answer.** It then gives the date to offer the customer, unless that date cannot move or the work arrives after the 70 working days it looks at.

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
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
python -m uvicorn promisedesk.main:app --port 8080
```

## Technical details

- **Privacy:** the plan stays in the browser's local storage. The server never receives it, so visitors do not see each other's changes.
- **Search:** it tries each possible change and each pair of them, then builds on the best plans up to six changes. With more than 120 possible changes, only the best 120 are paired. Beyond pairs the search is not exhaustive. A plan at the size limit can take half a minute.
- **Limits:** 40 people, 80 pieces of work, 70 working days. On-call people do no planned work. Estimates are taken as given.
- **Data:** one invented plan for Monday 11 January 2027. All day counts are working days.
- **Tests:** plans worked out by hand, broken input, and the steps of "Try it".
- **Not included:** a link to an issue tracker or on-call tool, sharing a plan between people, and part-time days.
