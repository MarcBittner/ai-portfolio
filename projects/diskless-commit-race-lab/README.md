# Diskless Commit Race Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://diskless-commit-race-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![Tokio](https://img.shields.io/badge/Tokio-async-2f56a8)](https://tokio.rs/)
[![Axum](https://img.shields.io/badge/Axum-web-2f56a8)](https://github.com/tokio-rs/axum)

A message log for Kafka clients can live in object storage, with servers that keep nothing themselves.
Then two servers can write at the same moment, and a message can get lost or stored twice. This tool tries
the possible orders of events, shows the shortest one that does damage, and proves the repair on running servers.

**Live demo: [diskless-commit-race-lab-demo.tanglement.dev](https://diskless-commit-race-lab-demo.tanglement.dev)**

The traffic is invented, and the object storage is a simulation.

![A batch stored twice by two engines, as a timeline of eight steps, with the commit rules beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/diskless-commit-race-lab/docs/screenshot.png)

## Try it

1. The first screen shows a batch that is stored twice after 6 steps: the commit worked, but its answer got lost. Press **Turn on:** Check again after a lost answer.
2. Now the cleaner deletes an upload while a slow engine still commits it. Press **Turn on:** Bar an upload before deleting it.
3. Now a producer resends to engine B, which does not know what engine A wrote. Press **Turn on:** Check the sequence in the shared log. The search goes through 44,661 states and finds no broken promise.
4. Press **Run real engines with these rules**. Three engines take 1,200 records over TCP while connections break and two engines are killed. A new engine reads the log back.
5. Clear one of the **Commit rules** and press **Run the engines again**. Records get lost or are stored twice.

## Screens

| Screen | What it does |
|---|---|
| Find the race | Searches the orders of events for your rules and traffic, or lets you pick the order step by step |
| Real engines | Puts load and faults on three engines, then compares the log with what the producers were told |
| Wire bytes | Explains the bytes of a Kafka request that you paste, and shows how an engine answers them |

## Why it is built this way

- **One commit code, two users.** The search and the engines drive the same state machine in `src/commit.rs`. The search replaces input and output with single steps, so a race found there points at code that runs. The network around it is covered by the load run only.
- **The commit number is the lock.** A commit is an object with the next number in its name, created only if that name is free. The storage decides which engine wins, so the engines need no coordinator. The price: on a busy log the losers read and try again.
- **A lost answer is a question for the log.** After a timeout the engine reads the log and looks for its own upload. A resend is recognised by the producer's sequence number. As in Kafka, the last five batches of a producer keep their offset.
- **The cleaner has to ask, too.** An upload without a commit can be a leftover or just slow, and waiting longer does not settle that. The cleaner writes a bar into the same log first. An engine that finds its upload barred uploads it again.
- **The search is complete only for small traffic.** The start setting has two producers with one batch each, one resend and one lost answer. A larger setting can reach the limit of 250,000 states, and the screen then says that the search is not complete. The tests go up to three batches in flight.

![1,200 records written to real engines under faults and read back without loss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/diskless-commit-race-lab/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Kafka clients] -->|TCP| A[Engine A]
  P -->|TCP| B[Engine B]
  A -->|1. upload data| O[(Object storage)]
  B -->|1. upload data| O
  A -->|2. create commit n if free| L[(Numbered commits)]
  B -->|2. create commit n if free| L
  C[Cleaner] -->|bar, then delete| L
  R[Commit rules] --- A
  R --- B
  S[Race finder] --- R
```

## Stack

| Layer | Choice |
|---|---|
| Engines | Rust and Tokio, own reader and writer for the Kafka wire protocol and record batches |
| Search | Shortest order first; states it has seen are kept as hashes |
| Web | Axum, with CSS and JavaScript without a build step |
| Tests | cargo test: hand-worked commits, damaged requests, engines under load |

## Run it

Needs Rust 1.88 or newer.

```bash
cd projects/diskless-commit-race-lab
cargo test --release
KAFKA_PORTS=9092,9093 PORT=8080 cargo run --release
```

Open http://localhost:8080. `KAFKA_PORTS` also opens two engines for a client of your own, with the topic `orders`. `clients/check_client.py` writes 5,000 records with librdkafka and reads them back.

## Technical details

- **Protocol:** Produce 3 to 7, Fetch 4 to 6, ListOffsets 1 to 3, Metadata 1 to 4, ApiVersions 0 to 3 and InitProducerId 0 to 1. Checked with librdkafka 2.16 and kafka-python 3.0.
- **Hostile input:** a length in a request is compared with the bytes that are left before memory is reserved. A test feeds the parser requests with random damage.
- **Privacy:** settings stay in the browser. Pasted bytes are read in memory and not saved.
- **Load:** searches and load runs take turns, one of each at a time.
- **Data:** the simulated storage lives in memory and is gone after a restart. Its delays show the effect of faults, and not the speed of a product.
- **Not included:** a real object store, consumer groups, transactions, compaction, retention, checkpoints of the commit log, TLS and sign-in for clients.
