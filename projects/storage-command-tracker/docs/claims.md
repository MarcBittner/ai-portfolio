# Claims behind the README

Every number is in the code, tests or data, or follows from them:

- 340 | src/lib/fleet.ts siteTotals: 1340 kW load less the 1000 kW limit; read from the running app
- 1,140 | tests/fleet.test.ts, meterKw 1140 after a 200 kW discharge
- 990 | src/lib/fleet.ts siteTotals: 1340 less 200 less 150; read from the running app

## Corrected sentences

- "A note about an unconfirmed command may use only set sentences." | src/lib/explain.ts:22-38 | gave the check eight drafts for each of the five unconfirmed states, seven of them with a false or extra sentence such as "FW-1 is currently running at 150 kW."; those seven were dropped in every state
- "For a confirmed command only the unit, the numbers, the length and the layout are checked, so a false remark can get through." | src/lib/explain.ts:41-51 | for a confirmed command the check let "FW-1 is overheating." through and dropped "FW-1 runs at 900 kW."

## Not run

Every Try it step was done on the live address. Every command under Run it was run (the server on another port), and so were `npm run typecheck` and `npm run build`, on Node 20 (not Node 22).

## Pictures

Taken by me from the live address with headless Chromium: main.webp in step 3, after.webp after step 5.

## Unsure

- Whether the live note is worded by the model or is the fixed sentence changes between runs. The README says both can happen.
