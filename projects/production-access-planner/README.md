# Production Access Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://production-access-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

People in a small company often hold more access to live systems than their work needs.
This app reads access logs, suggests what to remove first, and then checks which real
tasks in a later month the new access would have blocked.

**Live demo: [production-access-planner-demo.tanglement.dev](https://production-access-planner-demo.tanglement.dev)**

The company, its people and its logs are invented.

![The ranked list of access changes with four summary tiles](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/production-access-planner/docs/main.webp)

## Try it

1. Read the four tiles at the top. With the starting settings, 2 routine actions would be blocked and 2 unusual actions would be stopped.
2. Press the "14 days" button to learn from a shorter history. The page now reports 3 blocked actions.
3. Press **Allow on request** on each blocked action. They leave the blocked list and are counted as going through after approval.
4. Move **Engineer-days available** to 0. No change is chosen and the database list is empty.

## What it does

| Part | What it does |
|---|---|
| Fix first | Ranks changes by risk points removed per engineer-day and picks what fits |
| Replay | Runs the last 30 days of actions against the new access |
| Who holds what | For each login and system, how much is held, used and kept |
| Database changes to review | Lists the matching `REVOKE` statements to read and apply by hand |

## Why it is built this way

- **The test month is kept apart.** The plan learns from the 14, 30 or 60 days before day 61 and is replayed on days 61 to 90. That is why a routine task can show up as blocked.
- **Unusual use does not earn access.** An action is unusual if it follows the person's last day, uses the shared login for a high-impact permission, exports over 1000 rows without a ticket, or is a high-impact action at night without a ticket. Such actions are left out of learning.
- **Risk points are a simple sum.** Each permission has an impact from 1 to 5, set in the sample data. The points are not a measure of real likelihood.
- **Day estimates are assumptions.** The effort for each change is written into the code, so the ranking depends on it.
- **Nothing is applied.** The app shows statements and changes no system.

![The replay with blocked routine work and stopped unusual actions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/production-access-planner/docs/after.webp)

A one-hour approval is part of the plan, not a working approval flow. **Allow on request** tells the replay to count those actions as approved.

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| S[Node HTTP server]
  S --> P[Planner and replay]
  P --> W[Generated sample logs]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node's built-in `node:http` |
| Front end | React 18 built with Vite |
| Storage | None, the logs are generated in code |
| Tests | Vitest |

## Run it

Needs Node.js (the Dockerfile uses 22).

```bash
cd projects/production-access-planner
npm install
npm test
npm run build
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`.

## Technical details

- **Sample size:** 10 logins and 4 systems, over 90 days of logs.
- **Settings:** the server accepts a history of 14, 30 or 60 days and a budget of 0 to 20 engineer-days. The slider goes to 15.
- **State:** the server keeps none. The page sends your settings with each request.
- **Privacy:** there is no sign-in, and no real logs are read.
- **Not included:** connections to a cloud account or database, an approval workflow, and any language model.
