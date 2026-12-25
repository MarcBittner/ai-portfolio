# Claims checked for the README

- "A claim is kept only when its cited line matches." | src/agents.ts:376 | npm run eval; degraded run failed groundedness
- "Digits in a rephrasing are compared with the claims." | src/llm.ts:18 | npm test; read grounded()
- "With no surviving claim, the app declines." | src/orchestrator.ts:130 | live demo refusal; runQuestion on "What is the dental member discount?" returned 8 claims
- "A change plan waits for a named person." | src/orchestrator.ts:120 | live demo: approved by a typed name
- "Shifted line numbers fail the gate." | src/eval.ts:127 | npm run eval -- --degraded: gate failed
- "Offline eval and regression gate: Scores on set questions, and a degraded run" | src/eval.ts:123 | npm run eval printed six questions
- "A reply such as "71 percent", when no claim holds 71, is replaced by the template answer." | src/llm.ts:18 | a second reader sent "71 percent" from a stand-in model service: the template answer was shown

## Not run

- npm start locally; the Try it steps were walked on the live address.
- The reject button.

## Pictures

Pending; to be taken from the live address.

## Unsure

Nothing.
