# Claims behind the README

Every number is in the code, tests or data, or follows from them:

- 340 | src/lib/fleet.ts siteTotals: 1340 kW load less the 1000 kW limit; read from the running app
- 1,140 | tests/fleet.test.ts, meterKw 1140 after a 200 kW discharge
- 990 | src/lib/fleet.ts siteTotals: 1340 less 200 less 150; read from the running app

## Not run

Every Try it step was done on the live address. Every command under Run it was run (the server on another port), and so were `npm run typecheck` and `npm run build`, on Node 20 (not Node 22).

## Pictures

Taken by me from the live address with headless Chromium: main.webp in step 3, after.webp after step 5.

## Unsure

- Whether the live note is worded by the model or is the fixed sentence changes between runs. The README says both can happen.
