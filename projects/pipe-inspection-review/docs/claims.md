# Claims

Run locally with Node 22: `npm ci`, `npm run typecheck`, `npm test` (7 of 7), `npm run eval`, `npm run build`. Try it was run on the live address with a headless Chromium.

## Claims checked

- "The server refuses the request while a finding on that pipe is unreviewed." | src/app.ts:85 | npm test; live page
- "The limit: there is no login, and one button confirms what is left." | web/main.tsx:166 | live page
- "The worst kept defect grade is multiplied by a consequence number from pipe size and distance to the creek and the school." | src/store.ts:31 | read score()
- "A template replaces it if it is longer than 700 characters or writes a run of the digits 0 to 9 that the facts do not contain." | src/brief.ts:17 | npm test
- "The same happens if it uses crack, root or deposit when no defect of that type was kept." | src/brief.ts:23 | npm test
- "The limit: the detection rules were written against the same generator, so the scores say nothing about real footage." | src/eval.ts:12 | npm run eval
- "A POST body over 8192 bytes is refused." | src/app.ts:20 | read the Fastify options
- "Review: relabelling keeps the detector's grade, and there is no way to add a defect the detector missed." | src/store.ts:78 | read review() and the routes

## Not run

- `docker build`: no Docker run here.
- A model gateway was not set locally; a model-written order was seen on the live address.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
