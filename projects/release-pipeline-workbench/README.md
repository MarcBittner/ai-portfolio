# release-pipeline-workbench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)

A workbench for the team that runs the delivery system other engineers ship through. It does three jobs: it shows where a CI/CD pipeline spends its time and what each change would save, it runs releases on a durable workflow engine that survives a dead worker, and it gives an engineer one page to start a release, approve it, and watch every zone roll out or roll back.

Everything is synthetic: pipelines, runners, zones and error rates are made up, and nothing is deployed anywhere.

## Try this (about 3 minutes)

1. **Speed up a pipeline.** `checkout-api` takes 23 min 30 s. The chart shows the critical path in orange. Tick *Restore the build cache* (saves 4 min 54 s) and *Scan beside the tests* (saves 3 min). Doubling the test shards or adding runners saves nothing alone; tick both and 2 min 30 s disappears, because more shards need more runners.
2. **Catch a bad template.** Open `ledger-worker`. It has a dependency cycle, a task that waits on a gate that does not exist, an image tagged `latest`, a deploy that is retried blindly, and tests with no timeout. The schedule refuses to run until it is fixed.
3. **Ship a release.** On the second tab pick *Clean release* and start it. The run builds, runs four test shards, scans, deploys the canary to `zone-a`, bakes for five minutes, checks health and then waits for a person. Approve it and it promotes to `zone-b` and `zone-c`.
4. **Lose a test runner.** *Lost test runner* fails shard 3 once. Only that shard runs again; the history shows the failed attempt and the retry.
5. **Roll back.** *Canary fails its health gate* rolls `zone-a` back and never touches the other zones. *Gate fails in the last zone* rolls back all three, newest first.
6. **Kill the worker.** *Worker dies after the canary deploy* stops right after the canary went out. Press *Start a new worker*: it replays seven recorded steps, runs one new one, and the canary is deployed exactly once.
7. **Ship changed workflow code mid-flight.** Press *Start a worker with reordered code*. The new code runs the scan before the tests, which does not match the history, so the run is refused with the exact step that differs instead of quietly running something else.

## Why it is built this way

- **Measure before changing a pipeline.** Each change is applied to a copy of the template and scheduled again, so the saving shown is a computed number, not a guess.
- **Durable by replay.** Workflow code is plain Go. Every activity result, failed attempt, timer and signal is an event in an append-only history. A restarted worker replays that history and only runs what is new.
- **Changed code is refused.** If replay finds the code now asks for a different step than the history recorded, the run stops with a clear error rather than diverging.
- **A deploy is not retried; its health gate is.** The linter flags a retried deploy because it can apply twice. Gates retry with growing backoff.
- **Rollback is part of the workflow.** Any failed gate or rejected promotion rolls back every zone already deployed, in reverse order.

## Technical details

- Go 1.22, standard library only. `internal/dag` is the template model (an Argo Workflows-style task graph with dependencies, fan-out items, retries and timeouts), linter, scheduler and what-if ranking. `internal/engine` is the replay engine (activity, signal, timer, retry with backoff, non-determinism check). `internal/ship` is the release workflow and its scenarios. `cmd/workbench` is the JSON API and static server.
- The UI is TypeScript (`cmd/workbench/web/src/app.ts`, strict mode, no framework), compiled to `app.js` at build time and embedded in the binary.
- API: `GET /api/pipelines`, `POST /api/plan`, `GET /api/scenarios`, `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/signal`, `POST /api/runs/{id}/worker`, `GET /health`. State is in memory and capped at 200 runs.
- Time is virtual: activities report how many seconds they took and the run keeps its own clock, so tests need no sleeps.
- Tests: `go test ./...` covers the scheduler and ranking, the lint rules, replay without re-running finished activities, single-use signals, non-determinism, retry accounting, every release scenario and the HTTP surface. CI also type-checks the UI.
- Run locally: `go run ./cmd/workbench` after `cd cmd/workbench/web && npm install && npm run build`.
