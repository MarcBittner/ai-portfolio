# Chain Node Upgrade Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://chain-node-upgrade-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?logo=kubernetes&logoColor=white)](https://kubernetes.io/)

A team that runs its own blockchain nodes upgrades them often. A new version can answer each request
and still serve old or wrong data, so an ordinary health check lets it spread. This app upgrades six
simulated nodes behind an ordinary check and behind one that looks at the chain, and shows what users would have been served.

**Live demo: [chain-node-upgrade-gate-demo.tanglement.dev](https://chain-node-upgrade-gate-demo.tanglement.dev)**

The fleet, the client versions and the faults are invented.

![A rollout that reported success while users read stale data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chain-node-upgrade-gate/docs/main.webp)

## Try it

1. Open the page. **Release** is set to `v1.15.0 that stops importing blocks` and **Health gate** to `Web check: RPC answers`. The outcome is "completed", yet **Worst share of reads with wrong data** is 100%.
2. Set **Health gate** to `Chain checks: sync, height, peers, block hash`. The outcome is now "rolled back" at batch 1 of 4, with 0% wrong reads.
3. Drag the slider under **Fleet at check** to 3. The first node still answers, but it is 30 blocks behind and **held out** of traffic.
4. Set **Release** to `v1.15.0 that computes blocks differently` and go back to the web check. Height and peers look normal, **Block hash** says "differs", and **Indexed blocks to redo** is 39.
5. Follow `Prometheus rules built from the same limits as the gate` to read them.

## What it does

| Part | What it does |
|---|---|
| Release | Picks one of four upgrades: frozen height, lost peers, different blocks, or no fault |
| Health gate | Picks the ordinary web check or the chain checks |
| Outcome | Shows how the rollout ended, the evidence for each bad node, and what to do next |
| Same release, both gates | Puts the two results side by side |
| Fleet at check | Replays the rollout one health check at a time, node by node |
| Alert rules | Serves the Prometheus rules as a file |

The same binary also has a `probe` command that checks a real node over JSON-RPC.

## Why it is built this way

- **Height, peers and block hash are part of health.** A frozen or forked node still answers, so the web check passes it. The chain gate compares it with a reference node. Limit: if the reference node has the same fault, the gate sees no difference.
- **One good answer is not enough.** An upgraded node must pass three checks in a row before it gets traffic. Limit: the simulation tests a node only while its batch is being replaced, so a fault that starts later would not roll it back.
- **The gate, the probe and the alerts share one set of limits.** They are constants in `health.go`, and a test fails if the committed alert file no longer matches them. Limit: the numbers in `deploy/statefulset.yaml` are written by hand and no test compares them.
- **The first batch is a single canary.** At most two nodes restart at once, so at least four of six keep serving in the simulation. Limit: on a real cluster you move the batches forward yourself by lowering the partition.

![The same release behind both gates, and the node that was held out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/chain-node-upgrade-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|release and gate| S[Go server]
  S --> M[Rollout simulation]
  M --> H[Gate rules and limits]
  H --> A[Alert rules]
  P[probe command] --> H
  P -->|JSON-RPC| N[Your node]
  P -->|JSON-RPC| R[Reference node]
```

## Stack

| Layer | Choice |
|---|---|
| Server and probe | Go 1.22, standard library only, one binary |
| Page | One HTML file with plain script, embedded in the binary |
| Alerts | A rules file in YAML, generated from the gate limits |
| Deployment example | Kubernetes StatefulSet with a readiness probe and a disruption budget |
| Tests | Go `testing` and `httptest`, with a fake node |

## Run it

Needs Go 1.22 or later. No keys, no database.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/chain-node-upgrade-gate
go test ./...
PORT=8080 go run .   # then open http://localhost:8080
```

To check an Ethereum-compatible node of your own against one you trust:

```bash
go run . probe --rpc http://127.0.0.1:8545 --reference http://reference-rpc:8545
```

## Technical details

- **Probe:** it calls `eth_blockNumber`, `eth_syncing`, `net_peerCount` and `eth_getBlockByNumber`, prints "ready" or the reasons, and exits 0 only when the node passes. With its `listen` option it serves `/metrics` instead.
- **Limits of the gate:** more than 5 blocks behind, or fewer than 8 peers, fails. The hash is compared two blocks below the lower of the two heights, so a short reorganisation at the tip does not fail a node.
- **Data:** the simulation has no randomness, so the same choice gives the same run. The server keeps no state.
- **API:** `GET /api/run` with `release` and `gate`, `GET /api/releases`, `GET /alerts.yaml` and `GET /health`. An unknown release or gate answers 422.
- **Tests:** the three faulty releases against both gates, the good release behind the chain gate, the probe against a fake node, the alert file, and the API.
- **Not included:** the probe has been run against fake nodes, not a live chain. The Kubernetes file has not been applied to a cluster. There is no sign-in.
