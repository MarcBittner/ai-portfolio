# Claims

- "Approval runs the checks again on the server." | src/app.ts:87 | posted approve with edited text: "Great for kids." and "A luxury home." got 422 with the check named
- "The limit: the checks are simple text rules, so a passing draft still needs reading." | src/checks.ts:22 | "Ideal for families." was approved as edited
- "Numbers written in digits are compared with the listing." | src/checks.ts:28 | "Now $1 million" was approved (reader run); "Now $650k." got 422; "Now four bedrooms." and "Has 2 bed and 3 bath." were approved
- "Some risky phrases are screened." | src/checks.ts:3 | "Great for kids." refused; "Ideal for families." and "Great  for kids." (two spaces) approved
- "Model replies must have the right shape." | src/workflow.ts:61 | npm test: a reply in the wrong shape falls back to the template writer (7 of 7 passed)
- "A model gets at most two tries." | src/workflow.ts:46 | live walk: first model draft failed two checks, Repair passed all 7; npm test: a failed model draft is repaired once
- "A v1 draft that fails that check alone is shown as it is." | src/workflow.ts:59 | reader run with a stub gateway
- "**Privacy:** there are no accounts." | src/app.ts:56 | read; reset and state work without any sign-in
- "Each model call is stopped after 50 seconds." | src/workflow.ts:13 | read in the code, not run
- "The results screen starts with 20 invented reviews per prompt version." | src/seed.ts:40 | counts in HISTORY add to 20 for v1 and 20 for v2; live table showed 20 after reset

## Run
Live address (agent-brand-marketing-studio.demo.tanglement.ai, same app as the .dev one, which the test browser could not load): Try it steps 1 to 5. Local: npm ci, npm run build, npm test (7 pass), npm start against a local PostgreSQL, under Node 18.

## Not run
The Dockerfile build. A model gateway on the local copy.

## Pictures
Pending.
