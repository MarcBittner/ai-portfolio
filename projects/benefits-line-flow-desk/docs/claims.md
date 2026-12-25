# Claims

- "The flow is written as Amazon Connect flow JSON." | src/cfn.ts:5 | tests: template content parses and takes the Lambda parameter; src/engine.ts runs the flow object
- "The server refuses to publish while a test call fails." | src/desk.ts:66 | tests: publish rejected until both branches are rewired
- "It runs the nine calls itself, so the greyed-out button is only a convenience." | src/desk.ts:68 | tests: publish called directly on the desk
- "A slow claims lookup is tried twice, then takes the error branch." | src/lambda.ts:16 | tests: WARN, WARN, ERROR then queued
- "Calls on the waiting change stay out of the records." | src/desk.ts:88 | tests: contact count unchanged
- "Version 8 adds the hold message and carries two wiring mistakes." | src/flow.ts:142 | live: three test calls fail before rewiring

- "The newest 500 are kept, and past that new contact IDs repeat." | src/desk.ts:87 | read

## Not run

- Docker image not built. Nothing was imported into Amazon Connect or deployed with CloudFormation.

## Pictures

pending

## Unsure

- docs/screenshot.png is the old picture and is no longer linked.
