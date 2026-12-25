# Claims

Run locally with Node 22: `npm ci`, `npm run typecheck`, `npm test` (8 of 8), `npm run eval` (passed). Try it was run on the live address with a headless Chromium.

## Claims checked

- "A diff of the two documents looks for a set list of breaking changes and gateway standards, and the model is only asked to write the notice." | src/review.ts:47 | npm test; npm run eval
- "The limit: it misses some changes, such as a removed document-wide security rule, a new list of allowed values on an old input, or a success code moved from 200 to 202." | src/diff.ts:78 | ran an added enum and a 201 to 202 move through review(): verdict ship
- "The model gets a fact list built from the findings." | src/server.ts:60 | read the notice route
- "It is replaced by the template if it uses the exact name of a known team that is not affected, leaves an affected one out, or uses a listed "safe" phrase about a change that hits a team." | src/notice.ts:37 | npm run eval notice cases
- "Each reviews the description and document it is sent, and refuses a blocked result." | src/server.ts:68 | npm test
- "The audit trail is in memory, keeps the last 200 entries and is shared by all visitors." | src/server.ts:22 | read record()

## Not run

- `docker build`: no Docker run here.
- A model gateway was not set locally.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
