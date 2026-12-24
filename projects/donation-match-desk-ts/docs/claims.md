# Claims

Runs were made on a local copy: `npm install`, `npm run build:web`, `npm start`, with and without a stand-in gateway on `LLM_GATEWAY_URL` whose reply was typed by hand. A Chromium browser did the page steps.

- "**The model does not choose who gets goods.**" | src/match.ts:74, src/match.ts:21, src/service.ts:40 | A script allocated all eight donations on the full data: 24 shares, none to a charity with revoked status or a lapsed date, none over 35%, no negative free capacity. `src/service.ts` does not import the model code.
- "**A model reason with a new number is dropped.**" | src/llm.ts:34, src/server.ts:78 | Stand-in replies to `/api/explain`: "It is 3 miles away with cold storage." was shown as model text; "It is 999 miles away." was replaced by the checks; "It is twelve miles away and closed." was shown, which is the stated limit.
- "**A question becomes a filter, not SQL.**" | src/ask.ts:9, src/ask.ts:62 | Stand-in reply `{"category":"x; DROP TABLE charities","state":"ZZ"}` gave no filter and the rules answered; `{"category":"apparel","state":"OH"}` for a soap question was used, which is the stated limit.
- "**The app works without a model.**" | src/llm.ts:6, src/llm.ts:23, src/ask.ts:61 | With no gateway and with a gateway that answers 500, "soap in Texas" was read by the built-in rules as hygiene, TX, and the label said so.
- "One press gives a charity at most 35% of what is unplaced, and no more than its free capacity this week." | src/match.ts:68, src/match.ts:75 | The default share is 0.35. The same script found no share over 35% of its load.
- "The limit: the rules know a short word list and 15 states." | src/ask.ts:7 | Counted the codes in `STATES`.
- "**Tests:** ten tests cover the rules, the share cap, the shipment order, the impact count, the filter checks, the fallback and the HTTP errors." | test/core.test.ts:12, test/app.test.ts:8 | `npm test`: 10 tests, 10 pass.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.
- A real model: none was available, only the stand-in gateway.

## Pictures

Pending: `main.webp` and `after.webp`.

## Unsure

None.
