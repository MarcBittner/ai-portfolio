# Claims

- "Fixed rules decide, not a model." | src/rules.ts:121 | read review(): no network or model call; ran the four samples on the live demo
- "The same diff and run record give the same findings." | src/rules.ts:121 | read: pure function of the change; probe with a split log call reported no phi-in-logs
- "A claim containing "all pass" or "all tests pass" is blocked when the record shows failed or skipped tests." | src/rules.ts:93 | live demo sample 2 (3 skipped); probe with "Tests pass" and 1 failed gave no claim-not-true
- "Each eval is judged on its own." | src/rules.ts:97 | probe 0.90 to 0.84 flagged; live demo 97% to 82% flagged while 91% to 90% was not
- "Approval does not override a block." | src/main.ts:56 | POST /api/approve on a blocked entry answers 409 in the test
- "A drop of six points or more blocks." | src/rules.ts:97 | probe 0.90 to 0.84 flagged
- "Checks an "all tests pass" claim against the run, and eval scores for a fall" | src/rules.ts:93 | live demo sample 2
- "The approval request is refused for a change that was blocked or held." | src/main.ts:56 | test "refuses to approve a blocked change and approves a passing one" passes (10 of 10)
- "The log shows edits to past entries." | src/evidence.ts:29 | test "detects an edited entry" passes
- "A diff over 60,000 characters is refused." | src/rules.ts:123 | read; body over 200,000 bytes is also refused at src/main.ts:25
- "It keeps the last 200 entries and a restart clears it." | src/evidence.ts:19 | read
- "A run record with the wrong shape can end in an "internal error" reply." | src/main.ts:73 | probe with an empty manifest threw a TypeError, which the server maps to 500

## Not run

- None of the Try it steps: all five were done on the live demo except editing the boxes by hand.
- The `npm install` used `--no-package-lock` here so as not to add a file.

## Pictures

pending

## Unsure

none
