# Claims

- "The review rule follows the effect." | src/gate.ts:50 | live: CHG-104 needed two approvals, CHG-101 one
- "The author of a change cannot approve it." | src/gate.ts:92 | live: CHG-104 approval refused for its author
- "A canary runs after the checks." | src/gate.ts:107 | live: CHG-102 passed checks, then rolled back
- "A release sends other open changes back to checks." | src/gate.ts:120 | read; live audit log note
- "Sign-off is earned by shadowing." | src/gate.ts:128 | live: third shadowed review, then grant
- "A rollback needs unreadable rows from the change's own trial uploads and more than 1% of the batch unreadable." | src/gate.ts:107 | live: 2 of 123, 1.6%

- "The unit conversion is wrong: a high hs-CRP value reads 0.05, in range." | src/changes.ts:20 | live: FAIL line shows "got T1 0.05 in range"

## Not run

- Docker image not built. Try it steps were run on the live address with Chromium.

## Pictures

pending

## Unsure

- docs/screenshot.png is the old picture and is no longer linked.
