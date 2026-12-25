# Claims

Run locally on 2026-12-24 with Node 22: `npm ci`, `npm run typecheck`, `npm test` (9 passed), `npm run build`, `npm start`. A second copy ran with `LLM_GATEWAY_URL` pointing at a local stub that returns any reply we choose.

- "The store table changes: this tool counts 36,481 visits, against 23,019 under the shared rule." | src/server/visits.ts:30 | pressed the button in the local app and read both cards; the seed is fixed
- "Under **2. Build an audience from visits**, read the count of 4,558 devices." | src/server/visits.ts:37 | read in the local app
- "Set **At least this many visits** to 2 and it drops to 2,464." | src/server/visits.ts:46 | set the field in the local app and read the count
- "**Plain rules go first.**" | src/server/ask.ts:76 | asked the sales question with the stub answering a valid query: not answered, model not used; "Who visited Harbor Burger but not Patty Yard?" gave 0 devices, which is the stated limit
- "**A model reply must name real places.**" | src/server/ask.ts:68 | stub returned an unknown store, 99 visits, plain text, an empty object and HTTP 500: each ended "Not answered"; a valid reply that ignored part of the question was accepted, which is the stated limit
- "**The model writes the query, not the number.**" | src/server/ask.ts:96 | stub returned a query for one store: the count 1,599 equals that store's visitors in the table
- "**A weak result gets no cost figure.**" | src/server/measure.ts:49 | ran 600 campaigns with four budget and holdout pairs: no cost was given without a lift verdict; an audience of 289 devices was "too-small"

- "About one run in twenty still shows a small lift by chance." | src/server/measure.ts:33 | ran 1,000 campaigns at budget 100, holdout 20, on the default audience: 948 no clear lift, 52 lift; at budget 6000 all 1,000 showed a lift

## Not run

- Nothing in Try it. All Try it steps were done in a browser on the local build without a model and on the live address. On the live address one step 4 run showed a lift.

## Pictures

Pending. `docs/main.webp`: the page after loading. `docs/after.webp`: after Try it step 4.

## Unsure

Nothing.
