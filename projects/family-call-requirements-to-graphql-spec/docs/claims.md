# Claims

- "Scroll to the eval table to see how often the keyword rules are right on 32 labelled sentences." | lib/eval.ts:1 | npm run eval printed 32 labelled sentences
- "A model cannot switch a rule on." | lib/analyze.ts:51 | live demo sample 3: the model rules showed "model only: tick to accept" and stayed unticked; npm test injection case passed
- "The attacks are run as real GraphQL operations." | lib/scenarios.ts:1 | npm test passed; live demo showed gaps and error codes
- "Keyword matching reads words, not meaning." | lib/rules.ts:33 | local run: "Contacts are never blocked." gave R4 from keywords
- "The model summary is not checked." | lib/analyze.ts:91 | live demo sample 2: the summary spoke of a monthly reset the text did not state
- "A model also cannot untick a keyword match, right or wrong." | lib/analyze.ts:51 | read mergeRules
- "Nothing is stored between requests." | lib/engine.ts:87 | read the routes: each builds a new ledger
- "Tested with Node 22.24." | package.json:1 | npm test, eval and build on Node 22.24.0

## Not run

- `npm run dev` was run as `npx next dev` on another port.

## Pictures

- pending

## Unsure

- none
