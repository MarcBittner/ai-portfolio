# Claims

Run locally with Node 22: `npm ci`, `npm run typecheck`, `npm test` (11 of 11), `npm run eval` (passed). Try it was run on the live address with a headless Chromium.

## Claims checked

- "Rules flag a silent charger, a fault with a truck plugged in, and a stall." | src/detect.ts:22 | npm test; npm run eval; live page
- "It has to be on the list for that problem, and a move has to name a free charger at the same site." | src/agent.ts:107 | npm run eval gate cases
- "A proposal changes nothing until someone approves it." | src/state.ts:54 | read propose() and decide(); npm test
- "The limit: there is no login, so whoever holds the page is the operator." | src/server.ts:34 | read the server
- "It says whether a model drafted the plan or the rules plan was used." | public/index.html:126 | live page
- "Commands: shown as text and not sent anywhere." | src/agent.ts:115 | read the code: strings only
- "State: at most 300 browser sessions are kept, and a GraphQL request over 8000 characters is refused." | src/state.ts:68 | read depotFor() and the server

## Not run

- `docker build`: no Docker run here.
- A model gateway was not set locally; model drafts were seen on the live address.

## Pictures

Pending. A script adds `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
