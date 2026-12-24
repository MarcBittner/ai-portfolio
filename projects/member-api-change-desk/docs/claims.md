# Claims

Run locally: `npm ci`, `npm run typecheck`, `npm test` (8 pass), `npm run eval`, then the server on a port and a script calling review.ts and notice.ts. Try it was run on the live address with a headless Chromium.

## Claims checked

- "Code decides the verdict." | src/review.ts:46 | posted the three samples on the live page; verdicts came back before the notice
- "A diff of the two documents looks for a set list of breaking changes and missing standards, and the model is only asked to write the notice." | src/server.ts:60 | read server.ts; only /api/notice calls chat()
- "The limit: it misses changes outside that list, such as a new list of allowed values on an old input, a success code moved from 200 to 202, or a removed document-wide security rule." | src/diff.ts:93 | second reader posted these to /api/review: ship
- "The description you type is not sent to the model." | src/notice.ts:6 | read facts(): built from findings and impact only
- "The draft is checked before it is shown." | src/server.ts:63 | npm test and npm run eval: invented team, left a team out, cut off, false safety claim rejected
- "A blocked change is refused at approval and gets no agent tools." | src/server.ts:72 | live page: sample 2 refused; npm test covers empty tools
- "A simulated rollout through four regions that stops at a region with a high error rate" | src/rollout.ts:12 | live page with errors in centralus: eastus not-started
- "It is replaced by the template if it uses the exact name of a known team that is not affected, leaves an affected one out, or uses a listed safe phrase about a change that hits a team." | src/notice.ts:36 | npm run eval notice cases
- "The approve and tool requests each run the review again on the document they are sent." | src/server.ts:68 | live page: sample 2 refused; npm test

## Not run

- `docker build`: no Docker run here.
- A real model gateway was not run locally; the live page's gateway was used for Try it.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
