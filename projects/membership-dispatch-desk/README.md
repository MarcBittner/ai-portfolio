# Membership dispatch desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://membership-dispatch-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A home-repair membership needs to know who is doing each job. Members ask for a repair,
dispatchers scope and assign it, and handymen do it. This small app holds them to the
rules, such as who may close a job and how much one person can carry.

**Live demo: [membership-dispatch-desk.demo.tanglement.ai](https://membership-dispatch-desk.demo.tanglement.ai)**

The people, addresses and jobs are invented.

![The guided path, the job list and a refusal message](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/membership-dispatch-desk/docs/main.webp)

## Try it

1. Press "Run step 1": the demo data is reset, and a member files the request in the form. As first loaded, the form is vague, so the job opens as needs scoping.
2. Press "Run step 2": a dispatcher tries to assign the 6-hour deck job and is refused, because it needs an ops lead.
3. Press "Run step 3" and then "Run step 4": the faucet job goes to Hank, who then has three active jobs, and one more is refused.
4. Press "Run step 5" and then "Run step 6": another handyman cannot close Hank's painting job, and Hank closes it with a note.
5. Read **Request trace** at the bottom, then try other moves with the sign-in buttons. **Reset demo data** starts over.

Everyone using the demo shares the same jobs.

## What it does

| Part | What it does |
|---|---|
| Guided path | Walks six moves, some of them refused |
| Sign in as | Switches between a member, a dispatcher, two handymen and an ops lead |
| Jobs | Lists jobs, with a status filter and the moves to try |
| Request a repair | Opens a new job |
| Request trace | Shows recent calls, who made them and why one was refused |

## Why it is built this way

- **One function decides each move.** `mayMove` in `src/jobs.ts` takes the job, the move and the signed-in person, and decides whether the move is allowed. Limit: it covers moves, not who may read a job.
- **Only the owner starts or closes a job.** Closing also needs a completion note. Limit: anyone can sign in as anyone, because this is a demo.
- **A known long job needs an ops lead.** Above 4 hours, a plain dispatcher cannot assign it. Limit: a new clear request has no estimate yet, so it can be assigned without one.
- **A handyman holds at most three active jobs.** A move that would give a fourth is refused. Limit: the count lives in one server's memory.
- **A vague request waits for scoping.** The type "Not sure / other" or a note under ten characters holds it for scoping. It cannot be assigned until a dispatcher enters an estimate. Limit: with another type chosen, a long but unclear note passes.

![The request trace with the reason for each refusal](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/membership-dispatch-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[React page] --> S[Node server]
  S --> A[Token check]
  A --> R[Routes]
  R --> M[mayMove rules]
  R --> J[(Jobs in memory)]
  R --> T[Request trace]
```

## Stack

| Part | Choice |
|---|---|
| Server | node:http, TypeScript |
| Page | React, bundled with esbuild |
| Sign-in | HMAC signed tokens |
| Data | A Map in memory |
| Tests | node --test |

## Run it

Needs Node 22 and npm.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/membership-dispatch-desk
npm ci
npm test
npm run build
npm start      # http://localhost:8080
```

## Technical details

**Privacy.** The server sends a handyman their own jobs and the ready ones. After switching people, the page can show the previous list until you press **Refresh**. Other roles see the whole list, and a job's own address by number is open to any signed-in person.

**Limits.** A sign-in token lasts up to 15 minutes; press a sign-in button again after that. The trace keeps 40 calls and the page shows 12. When one person repeats a job request with the same Idempotency-Key, one job opens.

**Data.** Jobs reset when the server restarts, when you press **Reset demo data** and at step 1.

**Tests.** They cover sign-in, scoping, assigning, closing, reassigning, the repeated request and the reset.

**Not included.** A database, real accounts and notifications.
