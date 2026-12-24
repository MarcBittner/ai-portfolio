# Claims

Run on 24 December 2026 against the built app with Temporal's in-memory server, with Chromium for the page and curl for the API.

- "**A repeated request does not start a second bind.**" | src/main/java/dev/catbind/BindService.java:60 | pressed "Partner retries the same request": "duplicate key: first result returned", policies issued 1
- "Six copies sent together gave one policy." | src/main/java/dev/catbind/BindService.java:65 | break attempt with six parallel curl posts and one key: five marked duplicate, the same policy number in each, one charge
- "The same key with another quote also returns the first result, and pressing **Bind** again makes a new key and a new policy." | src/main/java/dev/catbind/BindService.java:56 | posted a Wake quote and then a Charleston quote with one key: the second returned the Wake policy and held nothing in Charleston. Pressed Bind four times for Galveston: four policies
- "**A payment timeout does not charge twice.**" | src/main/java/dev/catbind/Ledger.java:15 | bound with the timeout fault: payment on attempt 2, charged $3,750 once
- "The page shows $3,750 a year and each factor behind the price." | src/main/java/dev/catbind/Rating.java:26 | pressed Get quote with the default fields
- "**A failed bind is undone.**" | src/main/java/dev/catbind/BindWorkflowImpl.java:44 | storm fault and rejected risk: charged $3,750, refunded $3,750, county value unchanged
- "**The storm check runs twice.**" | src/main/java/dev/catbind/BindWorkflowImpl.java:39 | the storm fault passed the first check and was stopped by the second. The gap after it was read in the code

## Not run

- Every step on the live address https://cat-property-bind-workflow-demo.tanglement.dev: the network policy of the session that wrote this refuses the host. The steps were walked in Chromium against the same code running locally.
- `docker build` with the Dockerfile: no Docker daemon in that session. The README does not print the command.
- A bind against a separate Temporal server through `TEMPORAL_ADDRESS`: none was available, and the README lists it as not tested.
- A refund that keeps failing: the app has no such fault. The sentence rests on the five attempts and the missing handler in `BindWorkflowImpl.java`.

## Pictures

- `docs/main.webp` and `docs/after.webp` are pending. A script adds them later.

## Unsure

- Nothing left. Sentences that could not be shown were removed.
