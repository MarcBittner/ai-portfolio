# Claims

- "Scoring is done by fixed rules, not a model." | src/evals.ts:138 | read evaluateScenario: no model call; npm run eval passed
- "Resolution, escalation, policy and tone are checked on six scripted conversations." | src/evals.ts:4 | live demo showed 24 checks over 6 conversations
- "A suggested change is scored before you see it." | src/evals.ts:260 | read suggestSteering: projected count comes from evaluate(); live demo applied it and got the projected 24
- "The shipped server calls no model." | src/server.ts:5 | createApp is given no chat function; a second reader ran a fake gateway and it got no request
- "Review findings name a rule and a fix." | src/library.ts:330 | live demo review listed rule, message and Fix for findings
- "The score reads 17 of 24 checks, with a suggested change below." | src/evals.ts:138 | live demo after Autonomous and Save version
- "The score reads 24 of 24, and a new version is saved." | web/main.tsx:141 | live demo after applying the suggestion
- "Compliance goes from 10 to 100." | src/library.ts:513 | live demo review then fix
- "The server replaces unknown values with the defaults and keeps the escalation line between 40 and 90 percent." | src/harness.ts:49 | read normalizeConfig

## Not run

- The Docker image was not built.

## Pictures

pending

## Unsure

none
