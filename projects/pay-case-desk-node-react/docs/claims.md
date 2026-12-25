# Claims

- "The approval rules are one function." | src/cases.ts:29 | read mayTransition; src/router.ts calls it for each transition
- "A supervisor cannot approve any amount over 5,000 or any direct deposit change." | src/cases.ts:34 | npm test; locally, approved on C-1002 as supervisor gave 422
- "A repeated request can be made safe." | src/router.ts:97 | npm test: same key returns one case, a changed body gets 422
- "Refusals leave a record." | src/router.ts:46 | npm test: the trace records refusals with their reason
- "The API router keeps its last 40 calls with the reason, in memory, and each signed-in user can read them." | src/router.ts:47 | read the trace trimming
- "a list of three invented users" | src/auth.ts:6 | read USERS (see the report for names the lookup also accepts)
- "a button that walks six steps" | web/main.tsx:66 | counted the walk list
- "The API refuses a number outside 0 to 1,000,000, but a blank amount counts as 0." | src/cases.ts:44 | npm test; a second reader sent blank and null amounts
- "The Node server refuses API request bodies over 8,000 characters." | src/app.ts:17 | a second reader sent a 9,000 character note and got 413
- "four cases at start" | src/router.ts:11 | read seedCases

## Not run

- The container image was not built. There is no live demo to walk; Try it was walked on a local build.

## Pictures

pending; there is no live address, so they need a local run

## Unsure

none
