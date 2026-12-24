# Delivery pipeline console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-pipeline-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.24](https://img.shields.io/badge/Go-1.24-00ADD8?logo=go&logoColor=white)](https://go.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Temporal](https://img.shields.io/badge/Temporal-Go_SDK-000000?logo=temporal&logoColor=white)](https://temporal.io/)

When many teams release through the same pipelines, a slow step or a stuck run costs all of
them. This console is for the team that looks after those pipelines: it shows what to speed up
first, gets a stuck release moving, and keeps a record of who approved what.

**Live demo: [delivery-pipeline-console-demo.tanglement.dev](https://delivery-pipeline-console-demo.tanglement.dev)**

All services and people are invented. Steps are simulated, so nothing is built or deployed.

![The checkout pipeline, its critical path and the changes ranked by time saved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-pipeline-console/docs/speed.webp)

## Try it

1. On **Where the time goes**, tick **Restore the Go module and build cache** and **Scan beside the tests, not after them**. The pipeline drops from 23 min 45 s to 16 min 5 s. **Split unit tests into 4 shards** saves nothing, because unit tests are not on the critical path.
2. Set **Make a step fail** to **publish-image** and press **Start run**. After its retries the step fails and the run reads **failed: needs on-call**.
3. Press **Stop the worker**. The run reads **stalled: no worker**. Press **Start a new worker**, then **Retry this step**. Only that step runs again.
4. When the run waits for approval, type `dana` in **Acting as** and press **Approve**: the author is refused. Type `lee` and press **Approve**. The run passes.
5. Press **Verify chain**, then **Verify an edited copy**, which changes the approver and is caught.
6. Pick **ledger-worker** under **Pipeline** and open **Template and controls**. Four controls have findings and **Start run** is off.

## Screens

| Screen | What it does |
|---|---|
| Where the time goes | Critical path, and each proposed change ranked by the time it removes |
| Runs and on-call | Every run, the worker, step timeline, approve, retry or abandon, and the evidence record |
| Template and controls | The Argo Workflows YAML, editable, with policy findings |

## Why it is built this way

- **Measure before changing a pipeline.** Each change is applied to a copy of the template and the longest dependency chain is computed again, so a saving is a number for this pipeline and not a rule of thumb.
- **A stuck run is not restarted from the top.** The workflow waits for a person when a step fails. A retry signal schedules that step alone, and finished steps stay in Temporal's history.
- **A step takes effect once.** Temporal delivers a task at least once. Each step records a key of run and step when it applies, so a second delivery is ignored and the table says so.
- **The author cannot approve.** The rule lives in the workflow, not the page, so a direct API call is refused the same way, and the refusal is recorded.
- **Evidence shows editing.** Each event carries the hash of the one before it. Changing or removing a record breaks the chain at a numbered point.

![A finished run: timeline on the critical path, times applied and the evidence record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-pipeline-console/docs/run.webp)

## Architecture

```mermaid
flowchart LR
  B[React console] -->|JSON| A[Go API]
  A --> P[Template parser and policy checks]
  A -->|start, signal, query| T[Temporal server]
  T --> W[Go worker]
  W --> S[Simulated step activity]
```

## Stack

| Layer | Choice |
|---|---|
| Orchestration | Temporal Go SDK and the Temporal development server |
| Pipeline format | Argo Workflows YAML, the DAG subset |
| API | Go 1.24, standard library router |
| Console | TypeScript, React 19, Vite |
| Tests | Go tests with Temporal's workflow test environment, Vitest |

## Run it

Needs Go 1.24 and Node 22. The first start downloads the Temporal server.

```bash
cd web && npm ci && npm run build && cd ..
go run ./cmd/server          # http://localhost:8080
go test ./...
```

## Technical details

- Templates: one DAG entrypoint over `container` and `suspend` templates, with `dependencies`, `retryStrategy.limit` and `activeDeadlineSeconds`. Timings and proposed changes are `ci.dev/*` annotations. This is not an Argo cluster: no pods are created, and `activeDeadlineSeconds` is checked but not enforced.
- One pipeline second lasts 12 ms. A step sleeps that long, sends heartbeats and reports success.
- Controls checked: an approval before production, pinned images, no literal secrets, deadlines and no blind retry of a production deploy. They support change management evidence of the kind a SOC 2 audit asks for. They do not make a system compliant.
- Names typed into the console are not authenticated.
- State is in memory and shared by all visitors: the last 40 runs, at most 6 in flight. A stopped worker is started again after 90 seconds.
- Set `TEMPORAL_ADDRESS` to use an existing Temporal server, or `TEMPORAL_CLI` to point at an installed binary.
- Source-available for viewing and evaluation only; see `LICENSE`.
