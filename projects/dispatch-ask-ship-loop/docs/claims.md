# Claims

- "For flatbed jobs, p90 time to assign falls from 62 to 20 minutes, and the 10 minute target is not met." | src/loop.ts:18 | local build in Chromium: table 62 and 20, "not met"
- "Code computes the numbers and the verdict." | src/loop.ts:16 | local build without a model: numbers and verdict shown
- "Limit: the comparison is fixed to flatbed jobs and a 10 minute target, whatever request you type." | public/app.js:62 | read the button handler
- "Patterns decide which facts are missing." | src/gaps.ts:38 | read detection and question code; stub model run
- "Limit: a passing "today" counts as a deadline, and a model's question is not checked against its fact." | src/gaps.ts:38 | stub model run
- "\"Fifty percent\" passes, and so do computed numbers put in the wrong places." | src/loop.ts:31 | ran unknownNumbers("p90 rose from 20 to 62 minutes, down fifty percent"): no unknown numbers
- "Rules decide the patch review." | src/review.ts:28 | local build: flags shown with no model
- "Limit: the rules match text, so a lower-case `select` with no limit passes." | src/review.ts:10 | ran reviewCode on a lower-case select: no flags
- "Limit: a passing \"today\" counts as a deadline." | src/gaps.ts:8 | ran presentFacts("we lose money today"): deadline
- "Questions are asked about missing facts." | src/gaps.ts:29 | local build: five facts missing, five questions
- "The walkthrough runs without a model." | src/server.ts:26 | ran the walkthrough and Eval with no LLM_GATEWAY_URL
- "All five facts are missing and five questions appear." | src/types.ts:1 | local build, first sample
- "Why the target is missed:** 18 flatbed jobs share 2 flatbed drivers." | src/loop.ts:21 | local build note: "18 flatbed jobs share 2 flatbed drivers"
- "Eval:** 8 labelled messages and 6 labelled patches, too few to say how well it works on new text." | src/data.ts:74 | counted LABELLED_ASKS and PATCHES

## Not run

- The live address: it answers with a redirect to the source folder on GitHub, so Try it was run on a local build.
- No model steps: there was no gateway, so model questions, notes and comments were checked in code only.
- `npm test` passes on Node 20.20.2 (11 of 11). On Node 22 the test script cannot run the folder.

## Pictures

Pending. main.webp: after Run the comparison. after.webp: after Review it on the first patch.

## Unsure

Nothing.
