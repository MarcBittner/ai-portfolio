# Claims

- "The model writes the reply, code picks the step." | src/decide.ts:19 | live demo, four reports
- "A reply with a new figure is thrown away." | src/decide.ts:66 | live demo showed a draft rejected for numbers 9, 8
- "A question must ask something." | src/workflow.ts:118 | live demo: draft rejected for no question
- "The workflow waits for approval." | src/app.ts:55 | npm test: double approval
- "A bad rollout reverts." | src/decide.ts:53 | live demo with ship a bad fix ticked
- "The stages are 5, 25 and 100 percent of traffic, and errors over 1 percent stop it." | src/decide.ts:53 | live demo
- "Release timing: a release is suspect only if it reached the same service at most 15 minutes before the first symptom." | src/decide.ts:27 | npm test: release timing
- "Ask first: the step is a question when the worst metric is under 1.3 times its baseline, with a baseline under 0.5 counted as 0.5." | src/decide.ts:22 | read; vague report
- "State: the last 200 runs can be approved." | src/app.ts:9 | read
- "Four reports, sorted by priority, with blast radius and next step" | src/data.ts:31 | live board

## Not run

- `npm start` was run with an unreachable gateway and called over HTTP; the walk was on the live address.

## Unsure

- none

## Pictures

- pending
