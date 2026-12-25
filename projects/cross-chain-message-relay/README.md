# Cross-Chain Message Relay

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-chain-message-relay-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/cross-chain-message-relay/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A payment or order sent from one blockchain has to run on another one a single time, even when
the network fails or the first chain rewrites its recent history. This app is a small model of
that delivery, with cases you can run and change.

**Live demo: [cross-chain-message-relay-demo.tanglement.ai](https://cross-chain-message-relay-demo.tanglement.ai)**

All chains, keys and amounts are invented.

![A case with its four checks and tick-by-tick trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-chain-message-relay/docs/main.webp)

## Try it

1. Open the page. The case "Three transfers, normal conditions" has already run: four checks hold and the trace shows three deliveries.
2. Press **Destination fails the first deliveries**. The trace shows retries with growing waits, then three deliveries, none doubled.
3. Press **Relayer crashes right after delivering**. The relayer forgets what it did and delivers again. The destination answers already-done.
4. Press **Replay, tampered payload and forged signatures**. The trace shows three refused attacks and there are still three executions.
5. Press **Source chain reorganises, 3 confirmations required**, then **Same reorg, only 1 confirmation required**. The first executes nothing. The second runs a transfer that chain A no longer holds, and "No phantom transfer" reads VIOLATED.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Seven ready cases, each with a short story and its expected outcome |
| Adjust the parameters | Change confirmations, signatures required, failures, reorg and more, then press "Run it" |
| What the invariants say | Four checks on the run: nothing executed twice, no phantom transfer, quorum, and accounted for |
| What happened, tick by tick | Events such as sends, retries, deliveries, reorgs, restarts and refused attacks |

## Why it is built this way

- **The destination remembers what it has run.** The gateway keeps the ID of each executed message and refuses a repeat, so a rescan does not run it a second time. The limit: that memory lives for one run of the model, in the same process.
- **A signature covers a hash of the message fields.** The gateway recomputes the ID from the message, counts each validator once and needs the set number of valid signatures. The limit: the fields are joined with a bar character, so moving a bar between sender and payload keeps the hash. The validators also sign what the relayer hands them without checking chain A.
- **The relayer waits for confirmations.** Depth is checked when the relayer first picks a message up, and again only after a crash wipes that record. The strict reorg case executes nothing. The limit: a reorg as deep as the confirmation count, or deeper, can still leave a delivered message with no source.
- **Retries stop.** A failed delivery waits 2, 4, then 8 ticks, and after the set number of attempts it is marked dead-letter. The limit: a relayer crash resets the count, and a run lasts 40 ticks, so a message can still be waiting at the end.

![A reorg after one confirmation, with the failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-chain-message-relay/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| H[Go HTTP server]
  H --> R[relay.Run]
  R --> A[Chain A with reorgs]
  A --> L[Relayer]
  L --> V[Validator signatures]
  V --> G[Gateway on chain B]
  G --> K[Four checks]
```

## Stack

| Layer | Choice |
|---|---|
| Logic | Go 1.22 package `relay`, standard library only |
| Signatures | ed25519 over a SHA-256 message ID |
| Page | One HTML file with its script, embedded in the binary |
| Container | Docker, distroless image; the build runs the tests |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/cross-chain-message-relay
go test ./...
go run ./cmd/relayd eval   # checks each case's overall pass or fail
go run ./cmd/relayd        # then open http://localhost:8080
```

## Technical details

- **Message ID:** covers source, destination, nonce, sender and payload. The block number is left out, so a reorg that moves a message keeps its ID.
- **Time:** a tick counter, not a clock, so runs repeat and tests do not sleep. Validator keys come from fixed seeds.
- **Crash:** the restart clears the relayer's delivery state, including dead-letter marks and attempt counts.
- **Limits:** 1 to 10 messages, 1 to 7 validators, 1 to 12 confirmations, 1 to 10 attempts and 0 to 30 destination failures. A request body is read up to 4096 bytes, and an unknown field in the first JSON object is rejected.
- **Privacy:** the server keeps no state between requests and asks for no sign-in.
- **As a library:** `relay.Run` takes a `relay.Params` and returns the trace and the check results; the server in `cmd/relayd` wraps it.
- **Tests:** they cover replay and tampering, counting a validator once, reorg depth, retry attempts, a crash, validators down, attacks, bad parameters and the HTTP endpoint.
- **Not included:** real chains, networking between validators, fees and a database.
