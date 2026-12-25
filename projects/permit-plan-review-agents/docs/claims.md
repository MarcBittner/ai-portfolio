# Claims

- "Code measures and decides." | src/rules.ts:132 | read runAgent and the three check functions; src/workflow.ts words comments only afterwards
- "A model sentence is checked for its digits." | src/llm.ts:40 | npm test: the model sentence must state both numbers and invent none
- "A failed agent makes the review incomplete." | src/workflow.ts:17 | npm test; run locally with Egress agent is down: INCOMPLETE
- "A near miss goes to a person." | src/rules.ts:25 | npm test: within 2% of the limit is a judgment call
- "An agent gets two retries with growing waits." | src/workflow.ts:23 | read AGENT_OPTS and engine backoff
- "Nine findings appear." | src/data.ts:1 | run locally: 9 findings on Rev A
- "seven findings fixed, one still open, one new and the ramp now a judgment call" | src/workflow.ts:42 | run locally: Rev B after Rev A gave 7, 1, 1, 1
- "Rules:** twelve, in three groups." | src/rules.ts:10 | counted RULES
- "It is dropped after 30 minutes without use, or sooner when more than 200 page states are held." | src/server.ts:20 | read sessionFor

## Not run

- The container image was not built. No model gateway was set up, so Word this with the model was not pressed.

## Pictures

pending; there is no live address, so they need a local run

## Unsure

none
