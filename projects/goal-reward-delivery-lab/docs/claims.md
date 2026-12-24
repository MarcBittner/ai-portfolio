# Claims in the README of goal-reward-delivery-lab

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 42 | src/sim.rs, run_stabilized owes 1 feed, 1 chat, 20 push and 20 wallet deliveries
- 13 | src/sim.rs, 20 fans less CRASH_AFTER = 7
- 12 | src/sim.rs, the 13 not marked as done less the one already paid
- 400 | tests/goal.rs, duplicate_goal_is_accepted_once

## Sentences

- "In this invented story, a developer takes over code that is half finished." | static/index.html:34 | read the page's own introduction
- "the wallet consumer restarts with 12 rewards still to pay. The log says 13, because one more was paid but not yet recorded." | src/sim.rs:293 | ran it on the live app: 13 still in the outbox, then fan-08: key already used
- "The slow service and the lost reply are timed pauses, and the lost reply runs past the 300 ms deadline of a gRPC call." | src/wallet.rs:49 | read: a 600 ms pause against a 300 ms deadline, and 60 ms per push in src/sim.rs
- "In the repaired version it comes after a payment and before that payment is recorded. In the inherited one it comes before the next payment." | src/sim.rs:175 | read both versions, and ran the crash alone on the live app: 7 paid, 13 not paid in the inherited one

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Rust 1.100.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows step 1. `after.webp` shows step 1 with the service log of step 2 open. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
