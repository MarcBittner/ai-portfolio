# Claims

- "The model gets small questions." | src/intake.ts:46 | read intake(): title always, team and priority only when null
- "Simple secrets are masked before a model call." | src/extract.ts:79 | local run: api_key value and email shown as [SECRET] and [EMAIL]; test "intake sends only redacted text to the model" passes on Node 20
- "Scout's reach is checked in code." | src/agent.ts:24 | local run: set_priority, PLAT-102 and WEB-201 blocked; MOB-301 blocked as not installed
- "A finished step is not run again." | src/agent.ts:45 | local run: crash after plan, resume, read and plan still ran once
- "Rule versions are scored against a gate." | src/eval.ts:74 | npm run eval: v0 and v2 BLOCKED, v1 PASS
- "Scores three rule versions on 30 labelled reports" | src/eval.ts:74 | npm run eval output x/30
- "Only the production version passes." | src/eval.ts:74 | local run, Check gate on each row
- "A tracker is dropped after 30 minutes idle." | src/server.ts:16 | read

## Not run

- The model path: no gateway here. It is covered by tests with a fake model.
- The live demo: taken down (scripts/not-live-demos.txt), the old hosts answer 404 or 502.
- npm test on Node 22 fails because a folder is passed to node --test; it passes (18 of 18) on Node 20, which the README names.

## Pictures

pending, to be taken from a local run

## Unsure

none
