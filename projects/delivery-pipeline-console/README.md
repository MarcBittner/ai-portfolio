# Delivery Pipeline Console

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-pipeline-console-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.24](https://img.shields.io/badge/Go-1.24-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Temporal](https://img.shields.io/badge/Temporal-Go_SDK-000000?logo=temporal&logoColor=white)](https://temporal.io/)

When many teams release through the same pipelines, a slow step or a stuck run costs all of
them. This app shows what to speed up first, gets a stuck release moving, and keeps a record
of who approved what.

**Live demo: [delivery-pipeline-console-demo.tanglement.dev](https://delivery-pipeline-console-demo.tanglement.dev)**

All services and people are invented. Steps are simulated, so nothing is built or deployed.

![The checkout pipeline, its critical path and changes ranked by time saved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-pipeline-console/docs/main.webp)

## Try it

1. On **Where the time goes**, tick **Restore the Go module and build cache** and **Scan beside the tests, not after them**. The pipeline drops from 23 min 45 s to 16 min 5 s. **Split unit tests into 4 shards** saves nothing, because unit tests are not on the critical path.
2. Set **Make a step fail** to `publish-image` and press **Start run**. After its retries the step fails and the run reads "failed: needs on-call".
3. Press **Stop the worker**. The run reads "stalled: no worker". Press **Start a new worker**, then **Retry this step**. The passed steps do not run again.
4. When the run waits for approval, type `dana` in **Acting as** and press **Approve**. The record shows the author refused. Type `lee`, press **Approve**, and the run passes.
5. Press **Verify chain**, then **Verify an edited copy**, which changes the approver and is caught.

Then choose `ledger-worker` under **Pipeline** and open **Template and controls**: **Start run** is off.

## What it does

| Tab | What it does |
|---|---|
| Where the time goes | Critical path, and each proposed change ranked by the time it removes |
| Runs and on-call | Runs, the worker, step timeline, approve, retry or abandon, and the evidence record |
| Template and controls | The pipeline's YAML, which you can edit, with policy findings |

## Why it is built this way

- **A saving is computed from the pipeline's own graph.** The ticked changes go onto a copy of the template, unless they break its graph, and the longest dependency chain is worked out again. The limit: step times are not measurements. They are written in the template, kept from 1 to 1800 seconds.
- **A retry runs the failed step alone.** After a step fails, the run waits for a person, then schedules that step again. The limit: a run times out after an hour, and the development server used here does not keep it through a restart.
- **A repeated delivery of a step counts once.** A step records a key of run and step when it applies, and a second delivery is marked as ignored. The limit: the key is kept in the program's memory, and the effect is simulated.
- **The author of a change cannot approve it.** While a step waits for approval, the workflow refuses the author's name, ignoring case and spaces at the ends. The limit: names are not authenticated, so another can be typed.
- **The record shows edits.** Each event carries a hash over its fields and the previous hash, so editing a stored field and leaving the hashes alone fails at a numbered record. The limit: recomputed hashes or records cut off the end can go undetected.

![A finished run with its timeline and evidence record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-pipeline-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React console] -->|JSON| A[Go API]
  A --> P[Template parser and policy checks]
  A -->|start, signal, query| T[Temporal server]
  T --> W[Go worker in the same program]
  W --> S[Simulated step activity]
```

## Stack

| Layer | Choice |
|---|---|
| Orchestration | Temporal Go SDK with the Temporal development server |
| Pipeline format | Argo Workflows YAML, the DAG subset |
| API | Go 1.24, standard library router |
| Console | TypeScript, React 19, Vite |
| Tests | Go tests with Temporal's workflow test environment, Vitest |

## Run it

Needs Go 1.24 and Node 22. With no Temporal server given, the first start downloads one.

```bash
cd projects/delivery-pipeline-console/web
npm ci
npm run build
npm test
cd ..
go test ./...
go run ./cmd/server          # http://localhost:8080
```

## Technical details

- **Templates:** one DAG entrypoint over `container` and `suspend` templates, with `dependencies`, `retryStrategy.limit` and `activeDeadlineSeconds`. Timings and proposed changes are annotations that start with `ci.dev/`. No cluster or pods are involved, and `activeDeadlineSeconds` is checked but not enforced.
- **Controls:** findings cover a missing approval before production, an untagged or `latest` image without a digest, a written value in a variable whose name contains `TOKEN`, `SECRET`, `PASSWORD` or `API_KEY`, a missing deadline, and a retry limit on a production step named deploy-something. Production is recognized by the step's name. Deadline and retry findings only warn. The checks skip `suspend` steps and read the template before the ticked changes, so a change can remove an approval unchecked.
- **Time:** one pipeline second lasts 12 ms.
- **Privacy:** there is no sign-in, and visitors share the runs.
- **Limits:** the last 40 runs are listed. A new run is refused when 6 of the listed runs are running, but simultaneous starts can pass. A stopped worker is started again after 90 seconds. A step gets at least 3 attempts, even with no retry strategy.
- **Settings:** `TEMPORAL_ADDRESS` uses an existing Temporal server, `TEMPORAL_CLI` an installed binary, `PORT` the port, `STATIC_DIR` the built page.
