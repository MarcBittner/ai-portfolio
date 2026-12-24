# Why did the remote build get slow?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://remote-build-slowdown-triage-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A customer of a remote build service says their build got slow. Is it the
service, or the customer's own change? This app reads the logs
of a good and a slow run, splits the extra time between causes and shows what each fix saves.

**Live demo: [remote-build-slowdown-triage-demo.tanglement.dev](https://remote-build-slowdown-triage-demo.tanglement.dev)**

The sample builds, hosts and code names are invented.

![The verdict and the causes of a slow build](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/remote-build-slowdown-triage/docs/screenshot.png)

## Try it

1. Open the page. The sample build went from 2m 30s to 14m 06s, and both sides share the blame.
2. In **Causes**, press **Environment variable changed**. You see the old and new `PATH`, the actions that ran again, and the next step.
3. Tick **Fixed** beside **Environment variable changed**, then beside **Waiting for a free executor**. The line under the table falls to 7m 14s, then to 6m 29s. Together they save 7m 37s, not the 10m 47s you get by adding them up.
4. Press **Try a cut-off upload**. The app refuses the damaged log and says after which action it breaks off.
5. Press "Use the 261 **complete actions**". Only those are compared, and the reply is marked as a draft not to send. **Reset sample data** brings the full sample back.

For your own builds, add two logs made with `--execution_log_json_file` under
**Your own logs** and press **Compare these two logs**.

## What it does

| Part | What it does |
|---|---|
| Verdict | Ours, theirs, both, none, or cannot say, with build times and confidence |
| Causes | Time added by each cause, whose it is, and the saving if only that one is fixed |
| Evidence | The actions behind a cause: changed variable, flag, file, pool or slow host |
| The chain that set the finish time | The actions that ran one after another in the slow build |
| Reply | A draft to the customer with the same figures |

It can name nine causes: executor queue, lost cache results, slow workers, slow file transfer,
changed environment variables, execution properties or flags, source edits and new actions.

## Why it is built this way

- **The extra time is replayed from the logs, not added up.** The app rebuilds the schedule from which action wrote which input. It caps parallel executions at the highest number seen, and reruns the build with each cause on or off.
- **The shares add up even when causes multiply.** Each cause gets its average effect over every order of switching them on (a Shapley split). The sum is the replayed difference. What the replay misses is shown as not explained.
- **A miss is traced to its root, as far as the log shows it.** An action that reran because an earlier one changed is charged to that earlier cause. Two reasons for one miss share it. An identical action that reran is charged to the cache. A new cache key that the log does not explain is charged to no one.
- **Slow workers are measured, not guessed.** Only actions that ran unchanged in both builds are compared, host by host. With fewer than five such actions, or fewer than three on a host, it names no slow host.
- **It says when it does not know.** Time that no action accounts for is shown. A damaged log, two different builds, or a missing queue time are reported as such. A log cut exactly between two entries is not noticed.

![Two fixes ticked: the joint saving, the evidence and the next step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/remote-build-slowdown-triage/docs/detail.png)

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

- **Privacy:** logs are held in memory and dropped after the answer. Values of variables and flags that look like secrets are hidden.
- **Limits:** 16 MB and 20,000 actions per log, two analyses at a time. The compact and binary log formats are not read.
- **Data:** the sample is generated in Go, the same on every start. The logs in `testdata` come from a tiny Bazel 7 build.
- **Tests:** hand-worked cases for the split, cache rules, job limit and slow host, a planted incident and damaged uploads.
- **Times:** build time comes from executed actions, because a cache hit can carry an older start time.
- **What the replay leaves out:** it cannot see other customers' load, so it cannot say how many executors to add.
- **Not included:** sign-in, history, build event streams, or a live cluster.
