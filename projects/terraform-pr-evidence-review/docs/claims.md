# Claims

- "Code sets the verdict and the model writes the comment." | src/narrate.rs:27 | cargo test --release; live comment written by the model with verdict unchanged
- "Some gaps in the account read stop a pass." | src/review.rs:273 | live PR #490: Cannot verify
- "A blocked or unverified change is not open to approval." | src/server.rs:175 | code read; cargo test --release
- "Some instructions written into a change are flagged." | src/guard.rs:14 | cargo test --release (scan cases)
- "Press **Eval**. A reviewer that reads only the change scores 9 of 24 on the prepared cases." | src/evaluate.rs:1 | /api/eval on a local run and the live Eval tab
- "The server turns down the approve request." | src/server.rs:175 | code read

## Not run

- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
