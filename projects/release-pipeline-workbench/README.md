# Release pipeline workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-pipeline-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

Engineers wait on the system that ships their code, and a bad release has to be undone
quickly. This app shows where a build and release pipeline spends its time and what each
change would save. It also runs a simulated release that a person approves, and shows what
happens when a step or a worker fails.

**Live demo: [release-pipeline-workbench.demo.tanglement.ai](https://release-pipeline-workbench.demo.tanglement.ai)**

All pipelines, runners, zones and error rates are invented. Nothing is deployed anywhere.

![Where one pipeline spends its time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-pipeline-workbench/docs/main.webp)

## Try it

1. The first pipeline takes 23 min 30s. Tick **Restore the build cache** (saves 4 min 54s), then **Scan beside the tests**. Together they save 7 min 54s.
2. Press "ledger-worker". The template check lists seven findings, among them a dependency cycle, and the pipeline cannot be scheduled.
3. Open **Ship a release**, keep **Clean release** picked and press **Start release**. It stops after the first zone and waits. Press **Approve promotion** and all three zones turn healthy.
4. Pick **Worker dies after the canary deploy**, press **Start release**, then **Start a new worker (same code)**. It replays seven recorded steps and runs one new one.
5. Pick **Clean release**, press **Start release**, then **Start a worker with reordered code**. The run is refused, and the message names the step that differs.

## Screens

| Screen | What it does |
|---|---|
| Speed up a pipeline | Three sample templates with their findings, a timeline, the critical path and four possible changes |
| Ship a release | Five release scenarios with zone states, the workers and the event history |
| How it works | A short description of the templates, the engine and the API |

The five scenarios are a clean release, a lost test runner, a failed health check in the first
zone, a failed check in the last zone, and a worker that dies.

## Why it is built this way

- **A saving is computed, not guessed.** Each change is applied to a copy of the template and scheduled again. Limit: the task times are sample numbers, and the cache saving rests on an assumed cut.
- **A new worker replays the history.** Step results, failed attempts, timers and approvals are recorded as events, and a finished step is read back instead of run again. Limit: the history is in memory and is lost when the server restarts.
- **Reordered steps stop the run.** When the new code runs a named step where the history recorded a step of the same type under another name, the run fails and says which. Limit: a timer and a step that swap places are not noticed, and inputs and retry settings are not compared.
- **A failed health check rolls zones back.** A rejected approval does the same, newest zone first. A deploy is tried once and its health check twice. Limit: a zone whose own deploy fails is not rolled back.

![A release with its zones and event history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-pipeline-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|JSON| S[Go HTTP server]
  S --> D[dag: check, schedule, savings]
  S --> R[ship: release workflow]
  R --> E[engine: replay and history]
  E --> H[(history in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go standard library only, with the page built into the binary |
| Screen | TypeScript without a framework |
| Engine | A small replay engine written for this app, in the style of Temporal |
| Tests | Go tests for the scheduler, the engine, the release workflow and the server |

## Run it

Needs Go 1.22 or newer and Node 18 or newer. Run from this folder. Build the page first,
because the compiled script is not kept in the repository.

```bash
cd cmd/workbench/web
npm install --no-package-lock
npm run build
cd ../../..
go test ./...
go run ./cmd/workbench   # http://localhost:8080
```

## Technical details

- **Templates:** an Argo Workflows-style task graph with dependencies, fan-out, retries and timeouts. It is not an Argo file format.
- **Releases:** each release runs the same fixed workflow of build, four test shards, scan and three zones. The service you pick is only a label, and the template on the first screen is not executed.
- **Time:** the release clock is simulated, so a five-minute wait finishes at once.
- **Storage:** there is no database. The server keeps the newest 200 runs.
- **Access:** there is no sign-in.
- **API:** `GET /api/pipelines`, `POST /api/plan`, `GET /api/scenarios`, `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/signal`, `POST /api/runs/{id}/worker` and `GET /health`.
- **No AI model** is used.
