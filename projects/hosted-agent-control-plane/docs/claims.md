# Claims checked for the README

- "The model asks and the platform decides." | src/policy.ts:50 | live demo: exfiltration blocked, forbidden tool blocked, email waited for approval
- "A reply has to name a known tool." | src/policy.ts:38 | node src/eval.ts: both malformed cases returned invalid_output
- "The incident draft is checked against its events." | src/platform.ts:266 | live demo: a model draft was rejected and the template shown; node --test
- "The memory limit is real." | src/sandbox.ts:28 | live demo: killed at the 48 MB limit, service still answered
- "It runs without a model." | src/llm.ts:24 | node --test and eval ran with no model service

## Not run

- npm run typecheck.

## Pictures

Pending; to be taken from the live address.

## Unsure

Nothing.
