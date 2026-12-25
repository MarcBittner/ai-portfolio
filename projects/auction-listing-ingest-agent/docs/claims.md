# Claims

- "A received feed that fails too often is held." | src/pipeline.ts:48 | live: the renamed feed was halted with 9 of 9 failing
- "Limit: kilometres sent in an unchanged miles column pass, and approving a proposal does not repeat this test." | src/canon.ts:45 | applied the kilometre change alone to dealer-b: published 9 of 9
- "Code tries first." | src/heal.ts:190 | live: renamed feed was fixed with "Model not asked"; the two-price feed asked the model
- "The mapping changes when you approve." | src/pipeline.ts:84 | live: approval logged mapping v2; approve button off on the abstained proposal; tests cover refusing it
- "The page says whether the model was asked." | public/app.js:63 | live: "Model asked on tier fallback" and "Model not asked"
- "It abstains when a required field has no source or under 90% of records pass." | src/heal.ts:259 | tests: removed price abstains; live: 0 of 9 pass abstained
- "7 kinds of change and an unchanged control on three feeds, plus one unclear case." | src/eval.ts:37 | npm run eval: 25 cases, wrong 0

## Not run

- Docker image not built. All Try it steps were run on the live address with Chromium.
- `npm test` was run with Node 20 (20 passed); on Node 22 it fails on the folder argument.

## Pictures

pending

## Unsure

