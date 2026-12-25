# Claims

- "**A failing check marks the change as blocked.**" | src/releasegate/compliance.py:66 | walked the public database and AI-written scenarios on the live address: BLOCKED
- "Each scenario names which checks fail, no scanner runs, and the release part below does not read this result." | src/releasegate/compliance.py:61 | read run()
- "**Each check is tied to the controls it supports.**" | src/releasegate/compliance.py:65 | walked the live address: each stage lists controls
- "**Drift gets a decision, not just a diff.**" | src/releasegate/drift.py:27 | Run drift check on the live address: each finding has an Action
- "Each finding says to apply, import or write the value into the code." | src/releasegate/drift.py:45 | pytest test_unmanaged_resource_is_import_and_scale_is_codify
- "**A rollback needs a real signal.**" | src/releasegate/rollout.py:49 | walked canary error spike: rolled back at 25%
- "The gate rolls back when the new version's error rate is more than 1.0 point worse, or its p95 latency more than 1.25 times the old one, on at least 400 requests." | src/releasegate/rollout.py:50 | pytest and live walk
- "The limit: a canary step with less traffic is let through unjudged, and at the last canary step the old version's figure comes from a single simulated request." | src/releasegate/rollout.py:78 | live walk of Clean release: 5% step passes on 300 requests; _window(rng, 0) gives n=1

## Not run

- Try it steps were run on the live address, except unticking was done on all four boxes at once.

## Pictures

- Pending.

## Unsure

- Nothing.
