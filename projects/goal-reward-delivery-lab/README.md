# Goal Reward Delivery Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://goal-reward-delivery-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Rust](https://img.shields.io/badge/Rust-000000?logo=rust&logoColor=white)](https://www.rust-lang.org/)
[![Axum](https://img.shields.io/badge/Axum-6E4AFF)](https://github.com/tokio-rs/axum)
[![Tokio](https://img.shields.io/badge/Tokio-2B2B2B)](https://tokio.rs/)
[![tonic](https://img.shields.io/badge/tonic-244C5A)](https://github.com/hyperium/tonic)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A football app owes every fan 10 coins when a goal is scored, and the goal must show in the
feed and the chat at once. In this invented story, a developer takes over code that is half
finished. The lab runs the same goal through that code and through a repaired version, while
you choose what breaks.

**Live demo: [goal-reward-delivery-lab-demo.tanglement.dev](https://goal-reward-delivery-lab-demo.tanglement.dev)**

All fans, coins and goals are invented.

![One goal with three faults: 1 of 4 checks pass before, 4 of 4 after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/goal-reward-delivery-lab/docs/main.webp)

## Try it

1. Leave the three ticked faults on and press **Score a goal**. Under **As inherited**, 1 of 4 checks passes: one fan is paid twice and 13 are not paid. Under **After stabilizing**, all 4 pass.
2. Open **Service log** in the right-hand column. Repeated payments get the answer "key already used, nothing moved", and the wallet consumer restarts with 12 rewards still to pay. The log says 13, because one more was paid but not yet recorded.
3. Untick those three, tick **Score provider sends the goal twice** and press **Score a goal**. The inherited code pays all 20 fans twice, 400 coins instead of 200.
4. Untick everything and press **Score a goal**. Both versions pass all 4 checks. Without a fault, the difference does not show.

## What it does

| Part | What it does |
|---|---|
| Match night faults | Four things that can go wrong, in any combination |
| As inherited | The result from the half-finished code: one task, one service after another |
| After stabilizing | The result from the repaired code, with the same faults |
| Fan wallets | Coins and notifications for each of the 20 fans, wrong ones in red |
| Service log | What each service did, with the time in milliseconds |
| What changed in the code | Each failure, its fix and the part of the code that does it |

## Why it is built this way

- **A retry cannot pay twice.** Each payment carries a key made from the goal and the fan. The key is saved in the same transaction as the payment, so a second try moves nothing.
- **A crash cannot lose a reward.** The goal and all 42 deliveries it owes are saved together before any work starts. A restarted consumer picks up what is not marked as done.
- **A slow service holds back only itself.** Each service has its own task and a queue of 4. Feed and chat no longer wait for notifications.
- **The same goal counts once.** The provider's event id is unique in the database.
- **The faults are staged.** The slow service and the lost reply are timed pauses, and the lost reply runs past the 300 ms deadline of a gRPC call. The crash stops a running task. In the repaired version it comes after a payment and before that payment is recorded. In the inherited one it comes before the next payment.

![The repaired code: retries that move nothing, in the service log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/goal-reward-delivery-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Goal event] --> O[(Outbox in SQLite)]
  O --> F[Feed]
  O --> C[Chat]
  O --> P[Push]
  O --> W[Wallet consumer]
  W -->|call with a key| S[Wallet service]
  S --> L[(Ledger and keys)]
  V[Supervisor] -->|restarts| W
```

## Stack

| Layer | Choice |
|---|---|
| Server | Rust, axum, Tokio |
| Wallet service over gRPC | tonic and prost, with the contract in `proto/wallet.proto` |
| Data | SQLite in memory through rusqlite |
| Page | one HTML file, built into the binary |
| Tests | `tests/goal.rs`, on the Tokio runtime |

## Run it

Needs a current stable Rust and a C compiler, because SQLite is built from source.

```bash
cargo test --locked
cargo run --release   # opens on port 8080
```

## Technical details

- **Both versions share the services.** `src/sim.rs` holds the inherited handler and the repaired one. `src/store.rs` holds the ledger, the keys and the outbox.
- **The four checks:** every fan is paid once, the pool pays what it owes, feed and chat show the goal within 300 ms, and each fan gets one notification.
- **Ledger:** every payment writes two entries, one for the fan and one for the reward pool, and the check adds them up to zero.
- **Privacy:** each run gets its own database and its own wallet server, so visitors never affect each other. Nothing is kept.
- **Limits:** 4 runs at once. The next visitor is asked to try again in a few seconds.
- **Tests:** each fault is run on both versions, and all 16 combinations on the repaired one.
- **Not included:** sign-in, a message broker, real push messages, and more than one process. Delivery is at least once, so a notification could repeat if its consumer died between sending and recording.
