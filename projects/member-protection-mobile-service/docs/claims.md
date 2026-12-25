# Claims

- "Scans are cheap to repeat." | src/scan.ts:67 | npm test; second press on the live demo served from cache
- "A result is cached for 60 seconds" | src/scan.ts:22 | npm test, cache expiry
- "no more than three source checks of a run go out at once" | src/scan.ts:21 | npm test, concurrency cap; live Ops showed peak 3
- "A failing source is set aside." | src/scan.ts:23 | live demo: failed, failed, skipped
- "Limit: a source that hangs without failing is not timed out." | src/scan.ts:105 | read one(): no timer around check
- "A repeat finding does not open a second case." | src/db.ts:15 | live demo: 2 cases after 6 scan runs
- "four attempts in all, then parked for replay" | src/pipeline.ts:6 | npm test, dead letter and replay
- "A member's scan uses the id in the sign-in token." | src/app.ts:100 | npm test, member scan confined to own account
- "An id sent with the request is ignored." | src/app.ts:100 | npm test sends bob-cfo as Alice
- "Limit: the demo tokens are public and the token check is not strict" | src/auth.ts:15 | curl with another word as the token answered 200
- "Some values are masked before storage." | src/pipeline.ts:33 | npm test, raw values never reach the database
- "can be stored readable" | src/pipeline.ts:33 | posted events with other shapes
- "checks five sources" | src/scan.ts:133 | live scan listed five
- "two show a listing for Alice" | src/scan.ts:105 | live scan

## Not run

- Run it: `git clone` was not run; a copy of the folder was used.
- Try it: all five steps were done on the live address with a headless browser at phone width.

## Pictures

Pending.

## Unsure

Nothing.
