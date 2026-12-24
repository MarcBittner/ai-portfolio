# Authoritative Multiplayer Sync Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://authoritative-multiplayer-sync-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

In an online game, players on slow connections still expect their character to move at once, and
they expect cheaters to be stopped. This lab simulates a game server, two clients and a bad
network, so you can change the delay and loss and see what the player sees and what the server knows.

**Live demo: [authoritative-multiplayer-sync-lab.demo.tanglement.ai](https://authoritative-multiplayer-sync-lab.demo.tanglement.ai)**

The network, the players and the server fleet are invented and simulated.

![Paths of the server, the player with and without prediction, and the other client](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/authoritative-multiplayer-sync-lab/docs/main.webp)

## Try it

1. Press **Good connection**. The table shows 0 **Prediction corrections**, and the green and blue paths match closely.
2. Press **Cross-ocean with a speed hacker**. The server rejects more than 100 inputs, and **Other client travelled** stays at 0 cells.
3. Untick **server validates inputs** and press **Run the simulation**. The same hacker now travels 47 cells.
4. Press **Drop inside the grace window**, then **Drop past the grace window**. The first session is recovered. The second expires and starts again.
5. Under **Scenario**, choose **Over capacity, drain with nowhere to go** and press **Place rooms and drain**. One room has nowhere to move, and one is queued.

## What it does

| Part | What it does |
|---|---|
| Authoritative state sync | Runs one simulated match and draws up to four paths on a map |
| Latency, jitter, loss | Fields to set the network, the players, an outage and the grace window |
| Dedicated-server fleet | Places rooms on servers by region and free slots, then empties one server |
| Tick-cost benchmark | Times the world step, plus the updates for four clients, on the machine it runs on |

## Why it is built this way

- **The server decides where players are.** With validation on, an input faster than the rules allow is refused and that player stands still. The limit: it checks the size of a move, and other kinds of cheating are not modelled.
- **The player's guess is corrected by the server.** The client moves at once, then replays its unconfirmed inputs on top of each server update. The limit: when the connection is still down or very bad at the end of a run, the two positions differ and the page says so. During a run the player can see small jumps.
- **Decoded updates match the server.** Once the client has confirmed an update, later ones hold only what changed since then, and each decoded update is compared by checksum. The limit: positions are rounded to 1/256 of a cell, and lost updates are skipped.
- **A short drop keeps the session.** Within the grace window the client gets the changes since its last confirmed update, or a full update when that one is more than 128 ticks old. After it, the player starts again at the spawn point. The limit: one player drops at a time, and sessions are not stored.
- **A room moves with its state, or the page says it cannot.** Emptying a server packs each room's state, unpacks it and compares the two. The limit: room states are generated for this check, not taken from a running match.

![A drop longer than the grace window: the session has expired and the player starts again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/authoritative-multiplayer-sync-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] -->|settings| S[Node.js server]
  S --> W[World step, 20 times a second]
  S --> N[Simulated network: delay, jitter, loss]
  C[Client prediction] -->|inputs| N
  N -->|inputs| W
  W -->|changes only| N
  N -->|updates| C
  S --> F[Fleet placement and draining]
  S --> B[Benchmark]
```

## Stack

| Layer | Choice |
|---|---|
| Server and simulation | TypeScript on Node 22, using `node:http` |
| Page | One HTML file with a canvas |
| Wire format | A Node `Buffer`, 10 bytes for each entity |
| Tests | `node:test`, 10 tests |

## Run it

Needs Node 22. The test command also builds the app.

```bash
npm ci
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** the server keeps no visitor data. Each run is computed from the settings you send.
- **Repeatable:** the network is random but seeded, so the same settings give the same run.
- **Checked wider:** 180 extra runs with 60 seeds, up to 600 ms delay and 30% loss, gave no checksum mismatch, and the player's position matched the server at the end of each.
- **Bytes saved:** in the cross-ocean preset, sending changes used 48.5% fewer bytes than sending full updates.
- **Fleet file:** the page prints an Agones `Fleet` manifest for the regions in use. It is text only and is not applied to a cluster.
- **Not included:** a game engine, real network traffic, encryption, and sending players only what is near them.
