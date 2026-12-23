# goal-reward-delivery-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://goal-reward-delivery-lab-demo.tanglement.dev

![the same goal through the inherited and the stabilized backend](docs/screenshot.png)

A goal is scored in a football app. Fans who called it are owed coins, their phones should buzz, and the feed and chat should show the goal at once. Those jobs belong to different services. In a half-finished backend, one slow or failing service means fans are paid twice, not paid, or see the goal late. This page runs one goal through the code as inherited and again after stabilizing, so the difference is visible. All fans and coins are invented.

## Try it

1. Leave the first three boxes ticked and press **Score a goal**. **As inherited** fails three checks and **After stabilizing** passes all four.
2. In **Fan wallets**, find the red numbers on the left: `fan-03` was paid 20 and the fans from `fan-08` on got nothing.
3. Open **Service log** under **After stabilizing**. The wallet consumer dies, restarts from the outbox, and resends are answered with "key already used, nothing moved".
4. Tick **Score provider sends the goal twice** and press **Score a goal** again. The inherited side now fails all four checks.
5. Untick every box and press **Score a goal**. Both sides pass: the inherited code is only wrong when something goes wrong.

## Why it is built this way

- Each service has its own Tokio task and a bounded `mpsc` queue. A slow push provider fills its own queue and waits there, while feed and chat carry on.
- The event and every delivery it owes are saved in one transaction (an outbox). A consumer that dies is restarted and reads what is still unmarked, so nothing depends on memory.
- Resending is safe because the wallet saves an idempotency key in the same transaction as the two ledger entries. A lost reply cannot move money twice.
- The wallet is reached only over gRPC with a versioned contract (`wallet.v1`) and a deadline on every call, so another team can change its inside without breaking callers.

## Technical details

- Rust, Tokio, axum for REST (`POST /v1/goals`, `GET /health`), tonic and prost for gRPC, SQLite through rusqlite.
- `src/sim.rs` holds both backends, `src/wallet.rs` the gRPC service, `src/store.rs` the ledger, keys and outbox. The faults are real: a late reply hits a real `tokio::time::timeout` and the crash is a real `JoinHandle::abort`.
- Each run gets its own in-memory database and its own wallet server, so visitors do not affect each other.
- Tests (`cargo test`, run in CI) cover each fault on both backends and all 16 combinations on the stabilized one.
- Not included: a distributed database, a message broker, sign-in, real push delivery, and more than one process. Delivery is at least once, so a push can repeat if a consumer dies between sending and recording it.

```sh
docker build -t goal-reward-delivery-lab . && docker run -p 8080:8080 goal-reward-delivery-lab
```
