# Agent Workflows That Ship Changes Safely

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://builder-agent-workflows-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)

A platform team wants an agent to do delivery chores, such as speeding up a slow build or
releasing a service, without breaking what runs underneath. This app runs those chores as
step-by-step workflows that retry, stop for a person before a marked step, and keep a log.

**Live demo: [builder-agent-workflows-demo.tanglement.dev](https://builder-agent-workflows-demo.tanglement.dev)**

The services, timings and failures are invented.

![Sample runs and a CI speed-up waiting for approval before merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/builder-agent-workflows/docs/main.webp)

## Try it

The demo is shared, so another visitor can change it while you look.

1. Press **Reset sample data**. Three runs appear: one succeeded, one in dead letter and one that needs approval.
2. Under **Workflow** choose "Speed up a slow CI pipeline", under **Service** choose "card-authorizer", type "demo-1" in **Request key** and press **Start run**. The run stops before "Merge to main".
3. Press **Approve**. The run succeeds and the merge step reads "pipeline 52 min to 27 min". Press **Start run** again: the page says the key was already used and nothing new starts.
4. Choose "Release through a canary", set **Inject a fault** to "Outage (keeps timing out)", type "demo-2" and press **Start run**. After four tries the test step fails and the run moves to dead letter. Press **Replay from dead letter**: the finished build is not repeated, and the run stops before "Promote to 100%".
5. Set the fault to "Bad change (breaks checks)", type "demo-3" and press **Start run**. The canary error rate is 4.8% against a limit of 1%, so the run is rolled back.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Metrics | Runs, successes, approvals waiting, dead letters, rollbacks, retries and duplicates ignored |
| Start run | Picks a workflow, a service, a fault to inject and a request key |
| Runs | Each kept run with its workflow, service and state |
| Step | A table of the chosen run's steps with state, tries and result |
| Approve, Reject, Replay | The decisions a person makes on a held or dead-lettered run |
| Audit log | What happened in the chosen run, in order |

## Why it is built this way

- **A workflow is a list of steps in one file.** `src/workflows.ts` names each step, what it needs and whether a person approves it. Steps that become ready together run side by side. Limit: a new kind of action needs new code.
- **A timeout and a bad change are handled differently.** A timeout is retried with doubling waits, up to four tries, then parked in dead letter. A bad change is undone at once, because retrying would not fix it. Limit: the split depends on the tool raising the right kind of error.
- **A repeated request key returns the first run.** A queue or a nervous client can deliver a request twice without starting a second run. Limit: the key is forgotten when its run is dropped to make room for newer ones, on **Reset sample data**, or when the server restarts.
- **The approval stop lives in the engine.** A step marked for approval stops there, whether the request came from the page or the API. Limit: there is no sign-in, so anyone who can open the app can approve, and a waiting run can be dropped to make room for newer ones.

![A release run in dead letter after four timed-out tries, with its audit log and a replay button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/builder-agent-workflows/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] -->|REST| A[NestJS controller]
  A --> E[Workflow engine]
  W[Workflow definitions] --> E
  E -->|calls| T[Simulated CI, cluster and git]
  E --> S[(Runs and keys in memory)]
  E -->|retries used up| D[Dead letter]
  D -->|replay| E
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, NestJS REST API |
| Page | TypeScript compiled by `tsc`, one HTML file and one stylesheet |
| State | TypeScript maps in server memory |
| Tests | Node's built-in test runner |

## Run it

With Node 22 and npm, run these and open port 8080.

```bash
npm ci
npm run build
npm test
npm start
```

## Technical details

- **No model:** the plans and results are fixed rules, not a language model. The CI system, cluster and git host are simulated.
- **Engine:** `src/engine.ts` schedules, retries, holds for approval, dead-letters, replays and rolls back. `src/app.module.ts` holds the API and the sample runs.
- **Replay** also clears the injected fault, as if the failing service had recovered. That is why it gets further the second time.
- **Undo:** a rolled-back release goes back to the previous version. A rolled-back speed-up closes its pull request. Rejecting a run does the same.
- **State:** held in memory and shared by all visitors.
- **Input:** the API refuses an unknown service or fault, and a request key that is not 1 to 60 unaccented letters, digits, underscores, dots, colons or dashes.
- **Packaging:** a two-stage `Dockerfile` is included.
- **Tests:** approval, rejection, retries, dead letter and replay, rollback, duplicate requests and the HTTP API.
- **Not included:** sign-in, a durable queue, running across several instances, and a real cloud or Kubernetes connection.
