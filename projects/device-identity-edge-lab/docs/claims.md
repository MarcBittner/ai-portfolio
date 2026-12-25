# Claims

- "It shows 33.5 new identifiers per 100 visits with script storage and 3 through the first-party proxy path." | src/sim.ts:74 | live matrix, safari row: 33.5 and 3
- "Four Safari and iOS WebView cells are flagged \"page\"." | src/policy.ts:119 | live: four alerts, safari and ios-webview, proxy-first-party and proxy-chips, all "page"
- "Churn for six browsers in four integration modes, from 400 simulated devices over 90 days" | src/policy.ts:21 | live matrix has 6 rows and 4 columns; src/sim.ts has 400 and 90
- "One identifier lives in several places." | src/sdk.ts:86 | local server in Chromium: ran SDK twice, same id
- "Clearing only the cookies keeps the identifier." | src/edge.ts:110 | cleared cookies and ran again: same id
- "Limit: clearing all of these stores gives a new one." | src/sdk.ts:86 | cleared cookies, localStorage and IndexedDB: new id
- "The server cookie is set without a `Domain`." | src/edge.ts:112 | read set-cookie from identify: no Domain attribute
- "An alert needs a real rise." | src/sim.ts:100 | `npm test` alert test passed; live baseline against Brave scenario flagged nothing
- "Churn must go up by at least 1.5 points and by a quarter of its old value." | src/sim.ts:100 | read the condition
- "Such a rise of 5 points or more is marked \"page\"." | src/sim.ts:107 | live alerts of +30 points and more were "page"
- "Each customer gets its own path." | src/edge.ts:10 | `npm test` path test passed; live Generate for acme-bank
- "Limit: without `EDGE_SECRET`, the secret is a default written in the source, so the path can be computed." | src/server.ts:10 | read the code
- "Events:** the server has an events route that keeps the last 200 in memory." | src/server.ts:70 | read the code; grep of src/sdk.ts shows no call to it
- "Trust:** the server accepts any well-formed identifier that the page sends when there is no cookie, so it is not proof of a device." | src/edge.ts:110 | called identify with a chosen hint and no cookie: it was returned

## Not run

- Docker image not built. `npm test` 7 passed and `npm run typecheck` clean locally; `npm start` not used, the server was started with `node src/server.ts`, which is the same command.

## Pictures

Pending. main.webp: page after Run SDK. after.webp: the comparison for the Safari scenario.

## Unsure

Nothing.
