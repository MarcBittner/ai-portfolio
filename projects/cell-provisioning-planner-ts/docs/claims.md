# Claims checked

- "Code decides and the model only writes notes." | src/engine.ts:88 | `npm test`; browser walk without a gateway
- "A model note is checked for numbers." | src/llm.ts:14 | `npm test` grounding test
- "Each run of the digits 0 to 9 in the reply must also appear in the facts sent, or a template is shown." | src/llm.ts:12 | `npm test` grounding test
- "A fix is labelled verified or not." | src/fixes.ts:115 | `npm test` fix test
- "Approval carries a plan hash." | src/engine.ts:150 | `npm test` stale hash test
- "Five problems are listed, such as 104 processors requested against a limit of 96." | src/checks.ts:40 | browser walk, local and live
- "The traffic cap is 30 percent by default; equal to the cap passes." | src/model.ts:11 | `npm test` cap test
- "Then open port 8080." | src/server.ts:97 | `npm start`
- "Eval" scores three scenarios | src/evaluate.ts:20 | `npm run eval` passed

## Not run
- The model gateway path locally: none configured.
- The Dockerfile: no Docker daemon.
- `npm run eval` rewrites eval-report.md; it was run in a copy.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure
None.
