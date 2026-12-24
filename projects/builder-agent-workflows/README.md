# Agent workflows that ship changes safely

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://builder-agent-workflows-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![NestJS 11](https://img.shields.io/badge/NestJS-11-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)

A platform team wants an agent to do delivery chores, such as speeding up a slow build or
releasing a service, without breaking what runs underneath. This demo runs those chores as
step-by-step workflows that retry, stop for a person before a risky step, and keep a record.

**Live demo: [builder-agent-workflows-demo.tanglement.dev](https://builder-agent-workflows-demo.tanglement.dev)**

The services, timings and failures are invented.

![Three sample runs and a CI speed-up waiting for approval before merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/builder-agent-workflows/docs/screenshot.webp)

## Try it

1. Press **Reset sample data**. Three runs appear: one **succeeded**, one in **dead letter** and one that **needs approval**.
2. Choose **Workflow** *Speed up a slow CI pipeline* and **Service** *card-authorizer*, type `demo-1` in **Request key** and press **Start run**. The two planning steps run side by side and the run stops at *Merge to main*.
3. Press **Approve**. The run succeeds and the merge step reads *pipeline 52 min to 27 min*. Press **Start run** again: the page says the key was already used and nothing new starts.
4. Choose *Release through a canary*, set **Inject a fault** to *Outage (keeps timing out)*, type `demo-2` and press **Start run**. After four tries the run moves to dead letter. Press **Replay from dead letter**: the finished build is not repeated, and the run stops at *Promote to 100%* for approval.
5. Set the fault to *Bad change (breaks checks)*, type `demo-3` and press **Start run**. The canary error rate is 4.8% against a limit of 1%, so the run is rolled back and not promoted.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Counters | Runs, successes, approvals waiting, dead letters, rollbacks, retries and duplicates ignored |
| Start form | Picks a workflow, a service, a fault to inject and a request key |
| Runs | Each run with its workflow, service and state |
| Steps | State, number of tries and result of each step, and what it waits for |
| Approve, Reject, Replay | The decisions a person makes on a held or failed run |
| Audit log | What happened in the run, in order |

## Why it is built this way

- **A workflow is data.** `src/workflows.ts` lists each step, what it needs and whether a person approves it, so a new chore is a new list. A step that needs a new kind of action still needs code.
- **Timeouts and bad changes are different errors.** A timeout is retried with doubling waits, up to four tries, then parked in dead letter. A bad change is rolled back at once, because retrying would not fix it. The split depends on each tool raising the right error.
- **A request key ships once.** A queue or a nervous client can deliver a request twice and the second delivery returns the first run. This holds while the run is kept: memory clears on restart.
- **The approval gate lives in the engine.** The page and the API both go through it, and a step marked for approval waits there. Anyone who can open the demo can approve, since there is no sign-in.

![A release run in dead letter after four timed-out tries, with its audit log and a replay button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/builder-agent-workflows/docs/dead-letter.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] -->|REST| API[NestJS controller]
  API --> Engine[Workflow engine]
  Defs[Workflow definitions] --> Engine
  Engine -->|calls| Tools[Simulated CI, cluster and git]
  Engine --> State[(Runs and keys in memory)]
  Engine -->|timeouts| DLQ[Dead letter]
  DLQ -->|replay| Engine
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, NestJS 11 REST API |
| Page | Plain TypeScript compiled by `tsc`, one HTML file and one stylesheet |
| State | In-memory maps |
| Tests | Node's built-in test runner |
| Packaging | Docker, two-stage build |

## Run it

Needs Node 22 and npm.

```sh
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

Or with Docker: `docker build -t builder-agent-workflows . && docker run -p 8080:8080 builder-agent-workflows`

## Technical details

- `src/engine.ts` schedules ready steps in parallel, retries, holds for approval, dead-letters, replays and rolls back. `src/app.module.ts` holds the API and the sample runs.
- The agent's plans are fixed rules, not a language model. The CI system, cluster and git host are simulated.
- State is in memory. It resets on restart, visitors share it, and older runs are dropped after 40.
- Tests cover approval, rejection, retries, dead letter and replay, rollback, duplicate requests and the HTTP API.
- Not included: sign-in, a durable queue, running across several instances, and a real cloud or Kubernetes connection.
