# Failover router for blockchain nodes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rpc-node-failover-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

An app that reads a blockchain depends on servers that can stall, fail or quietly fall behind.
This router sits in front of four of them, and the page shows what callers would get with and
without it.

**Live demo: [rpc-node-failover-router.demo.tanglement.ai](https://rpc-node-failover-router.demo.tanglement.ai)**

The nodes, the chain and their faults are invented and simulated. No real blockchain is contacted.

![Results for plain and health-aware routing with one node behind](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rpc-node-failover-router/docs/main.webp)

## Try it

1. The page opens with one node 40 blocks behind and runs a load test. Under **2. What callers saw**, round robin returns stale answers and health-aware routing returns none, although neither fails a request.
2. Press the "slow tail" button. The p99 latency is lower with health-aware routing, which sends a second copy of a slow read to another node.
3. Press the "down" or "erroring" button. Round robin passes failures to callers; health-aware routing gets answers from another node.
4. Under **4. Send one call**, press **eth_sendRawTransaction**. You see the route, with one node tried.
5. Press **Write the incident note**, then **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Break a node | Picks a fault and a node, then runs 600 requests under each policy |
| What callers saw | Success, failures, stale answers, latency and hedged reads |
| What each node did | Errors, timeouts, slow answers and lag seen under round robin, with a diagnosis |
| Send one call | Sends one JSON-RPC call and shows the nodes tried |
| Run the eval | Puts each fault on each node and scores the diagnosis |

## Why it is built this way

- **A node far behind gets no reads.** The router checks block height and skips a node more than 5 blocks behind the best one it has seen. A node it has not yet heard from is not skipped for lag.
- **The two listed send methods are tried on at most one node.** `eth_sendRawTransaction` and `eth_sendTransaction` are not retried or hedged, because a timed-out send may still have arrived. Other method names are treated as reads.
- **The diagnosis is not told which fault was injected.** Fixed thresholds on timeouts, errors, lag and slow answers name the fault. Lag is measured against the simulator's own chain height. They are tuned to clearly separated simulated faults.
- **A model may only reword the note.** Its text is replaced by a template if it contains a figure, a node name of the demo's form or an event tag that the check does not find in the facts. The check reads digits loosely, so some wrong figures and wrong words pass.

![What each node did and the diagnosis](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rpc-node-failover-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go HTTP server]
  S --> R[Router]
  R --> N[Four simulated nodes]
  S --> L[Load test and diagnosis]
  L --> R
  S -->|optional wording| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Router and server | Go, standard library only |
| Page | One embedded HTML file |
| Data | Simulated in memory |
| Tests | Go `testing` |

## Run it

Needs Go 1.22 or later. Open http://localhost:8080 after the last command. Without `LLM_GATEWAY_URL` a template writes the note.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/rpc-node-failover-router
go test ./...
go run ./cmd/rpcrouter eval
go run ./cmd/rpcrouter
```

## Technical details

- **Health-aware routing:** prefers lower recent latency in 20 ms steps, with ties rotating. A node due for a trial goes first, unless it is too far behind. A probe runs every 50 ms.
- **Health-aware reads:** a second node is tried after 40 ms, or at once if the first returns an error, with at most 3 nodes and a 300 ms deadline. The losing request is cancelled.
- **Send one call:** each call builds a fresh router, and the simulated result is a block height whatever the method.
- **Eval gate:** each true state must be identified in at least 90% of cases.
- **API:** `POST /rpc`, `POST /api/run`, `POST /api/explain`, `GET /api/eval`, `GET /api/scenarios` and `GET /health`.
- **Model:** the gateway is called over HTTP chat completions with no key or model name. The visitor header is a fixed label.
- **Not included:** websocket subscriptions, archive-node routing, caching and chain reorganisations.
