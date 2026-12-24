# Claims

Run locally: `npm install`, `npm run typecheck`, `npm test` (10 pass), `npm run build:web`, `npm start`. `npm ci` fails because the project has no lockfile. Try it was run on the live address with a headless Chromium.

## Claims checked

- "The four sources are healthy and 18 signals are stored." | src/sources.ts:26 | live page showed 18 signals stored, 4/4 healthy
- "The batch is held because the median price moved from 410 to 41000." | src/contract.ts:40 | live page
- "The held page is replayed and the card shows 8 signals." | src/desk.ts:165 | live page: 8 signals in 2 batches
- "A batch that fails the contract is not stored." | src/desk.ts:133 | live page: held cards kept their old signal count
- "The contract asks for at least three rows, no empty fields, web addresses that look like addresses, prices whose first number is above 0 and under 100,000, and a median price that has not moved more than five times either way." | src/contract.ts:23 | read check(); npm test
- "The limit: a price that triples, or a wrong word in a text field, passes and is stored." | src/contract.ts:39 | check() on tripled prices and on all names set to Sponsored: ok
- "A model's selectors must pass the same contract." | src/repair.ts:128 | live page: model selectors failed and rules were used
- "A repair waits for approval." | src/desk.ts:153 | live page; npm test
- "The held page is replayed." | src/desk.ts:160 | live page
- "The limit: one raw page is kept for each layout version, and one that still fails is dropped." | src/desk.ts:167 | read approve() and collect()
- "The server keeps the 50 most recent and drops older ones." | src/server.ts:38 | read deskFor
- "Sources: four page layouts built inside the program, each with an original and a changed version." | src/sources.ts:77 | read SOURCES

## Not run

- `docker build`: no Docker run here.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
