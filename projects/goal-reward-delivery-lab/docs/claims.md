# Claims in the README of goal-reward-delivery-lab

For the reviewer: numbers that are computed or read from the running page, and what was not checked.

## Numbers

- 42 | src/sim.rs, run_stabilized owes 1 feed, 1 chat, 20 push and 20 wallet deliveries
- 13 | src/sim.rs, 20 fans less CRASH_AFTER = 7
- 400 | tests/goal.rs, duplicate_goal_is_accepted_once

## Not run

- Every Try it step was run on the live address. Every command in Run it was run, with Rust 1.100.
- The container image was not built, and the README does not mention it.

## Pictures

Taken by us from the live address with a headless browser at 1360 px width, with no change to the page. `main.webp` shows step 1. `after.webp` shows step 1 with the service log of step 2 open. Both are cropped at the top or bottom only.

## Unsure

Nothing. Sentences that could not be proved were left out.
