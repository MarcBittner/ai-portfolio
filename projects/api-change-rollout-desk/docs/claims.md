# Claims

- "Code gives the verdict." | src/review.ts:52 | live demo verdicts for all three samples; npm run eval passes
- "The description is not sent to the model." | src/server.ts:60 | read: the prompt is facts(result)
- "The notice is checked." | src/notice.ts:26 | npm run eval: five bad notices rejected
- "Instructions aimed at a reviewer block the change." | src/review.ts:5 | live demo sample 2 blocked
- "Each decision is chained." | src/server.ts:17 | live demo: second record chained to the first
- "Three samples, with an editable OpenAPI document" | src/samples.ts:80 | live demo
- "It rolls back there and later regions do not start." | src/rollout.ts:18 | live demo eu-west-1

## Not run

- The Docker image.

## Pictures

pending

## Unsure

none
