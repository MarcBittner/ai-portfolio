# Finding customer problems before anyone reports them

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cs-signal-problem-finder-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Teams that look after business customers often learn about a problem late, when a renewal goes quiet. This app reads usage records for a set of customer accounts, ranks the problems it sees, checks product ideas against the same numbers, and shows what a small trial would decide.

**Live demo: [cs-signal-problem-finder-demo.tanglement.ai](https://cs-signal-problem-finder-demo.tanglement.ai)**

The accounts are invented, and the trial results are preset numbers.

![Ranked customer problems with the evidence under each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cs-signal-problem-finder/docs/main.webp)

## Try it

1. Open the live demo and read the top card, `CSMs override the health score instead of trusting it`. A CSM is a customer success manager, the person who looks after an account. It shows 13 accounts, $583k of yearly revenue (ARR) and 3 tickets filed.
2. Under step 2, press `Check against the data` on each of the three requests. The first two answer `push back`, with reasons and a smaller idea. The third answers `support`.
3. Press `Pilot on 3 accounts` on the top card. The result under step 3 says overrides went from 2 to 1.1 and `ship wider`.
4. Press `Pilot on 3 accounts` on `Playbooks get started and never finished`. A playbook is a checklist of steps for an account. This one moves from 6 to 5.5 and says `kill`, meaning stop.

## What it does

| Part | What it does |
|---|---|
| `1. Problems worth solving, ranked` | Four problem cards with account count, revenue, tickets, evidence, a small fix and a stop condition |
| `2. A product request comes in: does the evidence agree?` | Three fixed requests, each with a button that shows a verdict |
| `3. Ship small, then decide` | The results of the trials you have run, newest first |

The ranking multiplies revenue at risk, a preset confidence and the number of accounts, then divides by the days of work.

## Why it is built this way

- **The problem counts are computed from the account records.** Four rules pick accounts for hand-edited scores, heavy exporting, a changed main contact with falling logins, and unfinished playbooks. The limit: the four problems, their fixes and their confidence values are written in the code.
- **A request is answered with numbers.** Each verdict quotes counts from the same accounts. The limit: the first two verdicts are always `push back`; only the third depends on how many accounts match.
- **A trial can say stop.** A move of 40% or more says `ship wider`, 20% or more says `iterate`, and less says `kill`. The limit: the movement is preset for each problem, not measured.
- **Each card states a stop condition.** It is written before the trial. The limit: the trial decision does not read it, so the text saying the condition did not trigger is not a check.

![A trial result that says to stop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cs-signal-problem-finder/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[seeded account generator] --> A[problem rules]
  A --> S[Node.js HTTP server]
  R[fixed requests and trial numbers] --> S
  S --> P[web page]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript, run directly by Node.js with no build step |
| Server | `node:http` |
| Screen | One page with its script inline |

There is no database and no runtime package; the accounts are generated when the server starts.

## Run it

The manifest asks for Node.js 22.18 or newer. `npm install` needs the npm registry.

```bash
cd projects/cs-signal-problem-finder
npm install
npm test
npm start   # http://localhost:8080
```

## Technical details

**Data.** A generator with a fixed seed builds the accounts, so each start gives the same ones. Each account has a segment, revenue, a health score, eight weeks of logins, exports, playbooks, contact changes, tickets and score edits.

**Privacy.** The page has no sign-in and takes no typed input. The server keeps no record of what you press; trial results live in your browser tab and vanish on reload.

**API.** `GET /health`, `GET /api/problems`, `GET /api/requests`, `GET /api/requests/:id` and `POST /api/pilot/:id`. An unknown request or problem id gets a 404.

**Limits.** A trial always takes the first three accounts in a problem's list. Its before value, after value and confidence come from fixed numbers. Nothing is sent to a real customer system.

**Tests.** `npm test` covers the four problems, the ranking order, the three verdicts, two trial decisions and some of the routes.

**Not included.** A model, a database, live usage data, ticket import, or a way to add your own request.
