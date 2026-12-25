# Claims in the README

- "Code decides whether to call." | src/agent/turn.ts:87 | npm test; local Try it step 4
- "Calling hours and the weekly contact cap are checked before the call opens." | src/agent/policy.ts:30 | local calls: 10 pm and contact cap were blocked
- "Limit: the web request supplies the member's local hour, and the code trusts it." | src/api/app.ts:19 | read the request schema
- "Plan terms come from the credit union's policy." | src/agent/policy.ts:37 | npm run eval
- "The months and the monthly amount are computed in code." | src/agent/policy.ts:36 | local Try it step 1
- "Limit: acceptance is a word match, so \"no, that is not okay\" records a plan." | src/agent/intent.ts:16 | local: typed that sentence, outcome was payment plan recorded
- "Model wording is checked before it is sent." | src/agent/turn.ts:43 | npm test: invented claim was rejected
- "A reply with a threat word, a promise word, an unknown number or debt talk before the ZIP check is replaced by the scripted line." | src/agent/guard.ts:8 | npm test
- "One failed transcript blocks go-live." | src/evals/golden.ts:58 | npm run eval; local Try it step 5
- "The core stand-in saves no plan and no contact preference." | src/mcp.ts:31 | read the tool handlers; second reader ran it
- "Data: three member records in a fixed-width format, two credit unions and 17 golden transcripts in six groups." | src/core/legacy.ts:49 | npm run eval: 17/17 in six groups
- "Limits: a counter refuses more than 40 calls or replies a minute from one reported address, but it is easy to get round." | src/api/app.ts:36 | second reader sent requests past the limit

## Not run

- There is no live demo. The Try it steps were run locally with Temporal CLI 1.1.2 and no model.
- No model gateway was called. `npm run eval:promptfoo` and the Dockerfile were not run.

## Pictures

pending

## Unsure
