# Keeping large media available through a swarm

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://swarm-media-distribution-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-2021-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![axum](https://img.shields.io/badge/axum-0.7-333333)](https://github.com/tokio-rs/axum)

A large video or recording can vanish when the one server holding it goes away. This lab cuts
a file into pieces that can be checked, lets many peers pass them around, and shows what
happens when servers and peers drop out or cheat.

**Live demo: [swarm-media-distribution-lab.demo.tanglement.ai](https://swarm-media-distribution-lab.demo.tanglement.ai)**

The recording and the peers are invented, and the network is simulated.

![The share step comparing two ways of choosing pieces](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/swarm-media-distribution-lab/docs/main.webp)

## Try it

1. Press **Publish a 256 KiB recording**. You see 64 pieces, a fingerprint of the piece list, the author key, a signature and a magnet link.
2. Press **Run lookup**. A new node finds announced peers in a few rounds, with timeouts from offline nodes.
3. Press **Run both strategies**. With the starting values, 60 of 60 peers finish with rarest-first and 0 of 60 with sequential.
4. Press **Try the attacks**. The honest copy is accepted and each tampered one is refused with a reason.
5. Press **Two servers down**, then **All down**. The file completes in the first case and not in the second.

## What it does

| Step on the page | What it does |
|---|---|
| Publish | Hashes the pieces and signs the result |
| Find peers | Looks up peers in a simulated distributed hash table (DHT) |
| Share the pieces | Runs a swarm twice from the same settings, once for each way of picking the next piece |
| Attack it | Tries five kinds of tampering beside one honest copy |
| Independent servers | Fetches from three servers while you disable or corrupt them |

## Why it is built this way

- **A piece is accepted when it matches the signed list.** A changed piece is refused, and the receiver stops asking the peer that sent it. The limit: you must get the right root and author key from a trusted place.
- **The author signs one fingerprint of the whole list.** It covers the name, sizes and piece hashes, and the page's renamed and swapped-hash attempts fail. The limit: the check proves who signed, not that the content is good.
- **Rarest-first keeps scarce pieces moving.** Each peer asks for the piece its neighbours hold least. The limit: a piece that no peer copied before the seeds and mirrors left is lost to the swarm.
- **Peers are found two ways.** At the starting values a DHT lookup gives most neighbours and a tracker adds some. The limit: the lookup runs on simulated nodes, not a real network.

![Tampering attempts and the result of each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/swarm-media-distribution-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[axum API]
  A --> C[content: hash and sign]
  A --> D[dht: lookup]
  A --> S[swarm: tick simulation]
  S --> D
  S --> C
```

## Stack

| Layer | Choice |
|---|---|
| Language | Rust, 2021 edition |
| Web | axum |
| Hashing and signing | SHA-256 and Ed25519 |
| Page | One static file with its own script |
| Tests | Rust tests run by cargo |
| Packaging | Dockerfile |

## Run it

You need a current Rust toolchain. From this folder:

```sh
cargo test --release
PORT=8080 cargo run --release
```

Then open http://127.0.0.1:8080.

## Technical details

- **Simulation.** The swarm moves in ticks with a seeded random generator, so the same settings give the same result. A peer uploads and downloads at most two pieces per tick.
- **Endpoints.** `/api/manifest`, `/api/dht`, `/api/swarm`, `/api/attack`, `/api/servers` and `/health`.
- **Privacy.** No database and no sign-in. The demo signing key is derived from a fixed text in the code.
- **Tests.** Five tests cover signing and attacks, lookup with offline nodes, corrupt peers, piece selection and the servers.
- **Not included.** Real sockets, getting through home routers, a wire protocol and storage on disk.
