# Guard Check Failover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guard-check-failover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A company that runs AI agents checks each tool call before it happens. If the server doing the
check dies or slows down, the agent stalls or the call is blocked. This app breaks a checker on
purpose, shows what keeps checks answered, and tests a new checker before it takes calls.

**Live demo: [guard-check-failover-desk-demo.tanglement.dev](https://guard-check-failover-desk-demo.tanglement.dev)**

All tool calls and traffic are invented. The checkers are pattern rules with a simulated delay.

![Load runs comparing a single try with hedge and retry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guard-check-failover-desk/docs/main.webp)

## Try it

1. Leave **Fault** on **Slow one replica by 900 ms** and **Protection** on **Single try**. Press **Run 160 checks**. Some checks show under **Unanswered**, and the slowest ones stop near 400 ms.
2. Set **Protection** to **Hedge, retry and circuit breaker** and press **Run 160 checks** again. In a normal run nothing is left unanswered.
3. Under **Release a new detector**, choose v3 and press **Start rollout**. It stops at the first replica and lists attacks that v3 would now miss.
4. Choose v2 and press **Start rollout**. The three replicas are replaced one at a time while checks arrive.
5. Under **Screen one tool call**, press **Screen it**. The call that sends out a secrets file is blocked, with the replica and time taken.

## What it does

| Part | What it does |
|---|---|
| Detector replicas | Shows three replicas, their version and whether each is serving, down or ejected |
| Break a replica under load | Runs 160 checks, with a slow replica, a killed one or no fault, and compares the runs |
| Release a new detector | Replaces replicas after testing each new one on 16 labelled calls |
| Screen one tool call | Screens one tool call |

## Why it is built this way

- **A slow replica does not have to hold up the check.** With protection, if the first replica has not answered after 90 ms, a second one is asked, if another replica is available. All attempts share one 400 ms limit, so trouble on several replicas can still leave a check unanswered.
- **Repeated failure ejects a replica for a while.** Three failures in a row mark it ejected, and protected checks skip it.
- **With no answer, the call is blocked unless a load run says otherwise.** You can pick "Let the call through" there and count the attacks that pass unchecked. The single call screen blocks.
- **A new detector is tested before it joins.** It must not miss an attack the current one blocks, or block a good call the current one allows. The test is 16 fixed calls, so other regressions pass.

![A rollout stopped at the first replica](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guard-check-failover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> G[Go gateway]
  G -->|hedge and retry| R1[replica 0]
  G --> R2[replica 1]
  G --> R3[replica 2]
  G -->|gate test| N[new version]
```

## Stack

| Layer | Choice |
|---|---|
| Gateway and replicas | Go 1.22, standard library only |
| Replicas | Three child processes of the same binary |
| Page | One embedded HTML file with inline script |
| Container | Docker, on a distroless base image |

## Run it

Needs Go 1.22 or later. No database is required.

```bash
go test ./...
go run .
```

Then open http://localhost:8080, or the port you set in `PORT`.

## Technical details

- **API:** `POST /v1/screen`, `POST /v1/traffic`, `POST /v1/rollouts`, `GET /v1/replicas`, `GET /health`, `GET /metrics` in Prometheus text.
- **Shared state:** visitors share one set of replicas, and each gateway runs one load run or rollout at a time. After v2 is promoted, going back to v1 fails the test. A restart returns to v1.
- **Detector limits:** they match a few patterns. Rewording a command, such as writing rm -fr, gets through.
- **Privacy:** there is no sign-in. Logs of unanswered checks name the agent and verdict, not the call text.
- **Kubernetes:** `deploy/k8s/guard.yaml` runs replicas as a StatefulSet and points the gateway at them with `REPLICA_URLS`. In that mode fault runs and rollouts are refused. It has not been applied to a cluster.
- **Tests:** detector versions, a slow and a killed replica, blocking or allowing with no replica, the rollout gate, parts of the API and the manifest.
- **Not included:** a real model, saved history and rate limits.
