# A console for a private network, built on its own API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mesh-fleet-console-go-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A company that links its sites over a private network needs to see which machines are connected and what happens when one stops. This app draws that network, lets you take machines down, finds the quickest route, and turns a written request into a work checklist.

**Live demo: [mesh-fleet-console-go-demo.tanglement.ai](https://mesh-fleet-console-go-demo.tanglement.ai)**

The network is invented and nothing touches a real one.

![The network drawing, the peer list and the route tester](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mesh-fleet-console-go/docs/main.webp)

## Try it

1. Under **Peers**, press **Add peer** twice without changing the fields. One new peer appears, and the **API log** shows `Idempotent-Replay: true` for the second call.
2. Change the name, keep the key and press **Add peer**. A message says the key was already used with a different request.
3. Under **Route tester**, leave hq-gateway and branch-sf selected and press **Find route**. It reads 70 ms through lab-edge.
4. Press "Take down" on the lab-edge row, then **Find route** again. The route now goes through warehouse-gw at 75 ms.
5. Take down hq-gateway and warehouse-gw. A banner says the network is partitioned. Then press **Make plan** to get a checklist for the sample request.

## What it does

| Part | What it does |
|---|---|
| Topology | Draws the peers and links, with links to a stopped peer dashed |
| Peers | Lists peers, adds one and takes each up or down |
| Route tester | Finds the route with the lowest total latency between two peers |
| API log | Shows the last 8 calls the page made, with the start of each answer |
| From requirement to working software | Matches words in a request and lists API, screen and test work with open questions |
| Events | Lists the latest changes to the network |

## Why it is built this way

- **The page works through the public API.** Peers, routes, events and the checklist come from addresses under `/api/v1`, which another program can call too. The limit: the page draws the layout itself, and there is no sign-in.
- **A blocked route says why.** Between two known peers, the answer tells apart an end that is down from no live path between the two. The limit: the route is chosen by latency alone, and packet loss is ignored.
- **The checklist comes from fixed rules.** The same text gives the same list. The limit: it matches pieces of words, so "address" counts as "add".

![The network split into groups after three peers are down](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mesh-fleet-console-go/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|/api/v1| S[Go server]
  P[Other programs] -->|/api/v1| S
  S --> N[mesh: peers, links, routes]
  S --> R[mesh: checklist rules]
  N --> M[(Memory, one network per session)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | One HTML file with its own script, built into the program with `embed` |
| Tests | Go tests for the network rules and the HTTP answers |

## Run it

Needs Go 1.22 or newer.

```bash
go test ./...
go run ./cmd/server   # then open http://localhost:8080
```

`PORT` changes the port.

## Technical details

- **API:** `GET /api/v1/network`, `GET /api/v1/events`, `GET /api/v1/route?from=&to=`, `POST /api/v1/peers`, `POST /api/v1/peers/{id}/state`, `POST /api/v1/requirements` and `POST /api/v1/reset`.
- **Inputs:** names are 2 to 31 lowercase letters, digits or dashes, starting with a letter. Sites follow the same rule up to 21. A network holds up to 40 peers. A checklist request takes up to 600 bytes, at least 8 of them inside any outer spaces.
- **New peers:** each is added with at most two links, to peers that are up, with made-up latencies.
- **Routing:** Dijkstra's shortest path over links whose two ends are up. Partitions are the separate groups of live peers.
- **Sessions:** the page keeps a random id in the browser and sends it, so each browser gets its own network. Calls with no id share one. The server writes nothing to disk and keeps at most 200 networks. The id is not a password.
- **Not included:** real machines, a database, sign-in and measured latency.
