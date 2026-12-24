# Why did the remote build get slow?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://remote-build-slowdown-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A customer of a remote build service says their build got slow. Someone has to say whether the
service or the customer's own change caused it. This app reads the logs of a good run and a
slow run, splits the extra minutes between causes, and shows what fixing each one would save.

**Live demo: [remote-build-slowdown-triage-demo.tanglement.dev](https://remote-build-slowdown-triage-demo.tanglement.dev)**

The sample builds, hosts and code names are invented.

![The verdict and the causes of a slow build](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/remote-build-slowdown-triage/docs/screenshot.png)

## Try it

1. Open the page. The sample is already analysed: the build went from 2m 30s to 14m 06s, and both sides share the blame.
2. In **Causes**, press **Environment variable changed**. You see the old and new `PATH`, the actions that ran again, and the next step to take.
3. Tick **Fixed** beside **Environment variable changed**, then beside **Waiting for a free executor**. The line under the table shows the new build time. The second fix saves much less than it would on its own.
4. Press **Try a cut-off upload**. The app refuses the damaged log and says how many actions are complete.
5. Press **Use the 261 complete actions**. The result is marked partial, and the reply is marked as a draft not to send. **Reset sample data** brings the full sample back.

To use your own builds, go to **Your own logs**, add two files made with
`--execution_log_json_file`, and press **Compare these two logs**.

## What it does

The app has one screen.

| Part | What it does |
|---|---|
| Verdict | Ours, theirs, both, none, or cannot say, with build times and confidence |
| Causes | Time added by each cause, whose it is, and the saving if only that one is fixed |
| Evidence | The actions behind a cause: changed variable, flag, file, pool or slow host |
| Slow chain | The actions that ran one after another and set the finish time |
| Reply | A draft to the customer, built from the same figures |

The causes it can name are: executor queue, lost cache results, slow workers, slow file
transfer, changed environment variables, execution properties or flags, source edits and new actions.

## Why it is built this way

- **The extra time is replayed, not added up.** The app rebuilds the schedule from which action wrote which input, keeps the observed limit on parallel executions, and reruns it with each cause switched on or off.
- **The shares add up even when causes multiply.** A queue hurts more when many actions miss the cache. Each cause gets its average effect over every order of switching them on (a Shapley split).
- **A miss is traced to its root.** An action that reran only because an earlier one changed is charged to that earlier cause. An identical action that reran is charged to the cache, on the platform side.
- **Slow workers are measured, not guessed.** Only actions that ran unchanged in both builds are compared, host by host. With fewer than five, the app does not judge worker speed.
- **It says when it does not know.** Time that no action accounts for is shown. A damaged log, two different builds, or a missing queue time are reported as such.

![The chain of actions that set the finish time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/remote-build-slowdown-triage/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Two execution logs] --> P[Parser]
  P --> C[Match actions and classify misses]
  C --> R[Replay every mix of causes]
  R --> S[Shares, slow chain, reply]
  S --> U[React screen]
  G[Sample generator] -->|two logs| U
  U -->|upload| P
```

## Stack

| Layer | Choice |
|---|---|
| Server and analysis | Go, standard library only |
| Screen | TypeScript, React 18, Vite |
| Data | None stored. No database and no model |
| Tests | `go test` and Vitest |

## Run it

Needs Docker.

```sh
docker build -t slowtriage .
docker run --rm -p 8080:8080 slowtriage
# then open http://localhost:8080
```

To work on it, with Go 1.23 and Node 22:

```sh
cd web && npm ci && npm run build && npm test && cd ..
go test ./... && go run ./cmd/server
```

## Technical details

- **Privacy:** logs are parsed from the upload stream and dropped after the answer. Nothing is written to disk. Values of variables and flags that look like secrets are hidden.
- **Limits:** 16 MB and 20,000 actions per log, two analyses at a time. The compact and binary log formats are not read.
- **Data:** the sample is generated in Go and is the same on every start. The test logs in `testdata` were written by Bazel 7 from a tiny local build.
- **Tests:** hand-worked cases for the split, the cache rules, the job limit and the slow host, a planted incident the analysis must find, and the upload failures.
- **Times:** build time comes from executed actions only, because a cache hit can carry the start time of an older run.
- **What the model leaves out:** other tenants' load is seen only as measured queue time, so the app cannot say how many executors to add. A log cut exactly between two entries looks complete.
- **Not included:** sign-in, history, reading a build event stream, or a connection to a live cluster.
