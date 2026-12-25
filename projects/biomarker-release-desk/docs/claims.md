# Claims

- "A draft is tested on examples from its spec." | src/gates.ts:9 | local: change 1 failed both, passed with offset 2.152
- "Limit: the tests check the listed values and no others." | src/gates.ts:9 | read
- "A replay shows what would change." | src/gates.ts:34 | local: rejected 6 to 0; 7 flag changes on change 2
- "Editing a draft clears the review and both approvals." | src/store.ts:204 | read
- "The server enforces the gates on deploy." | src/store.ts:255 | tests: deploy refused with 409
- "The automated review does not approve." | src/store.ts:224 | tests and local run: review sets no approval

- "Press **Reset sample data**. The page shows 6 HbA1c readings rejected. **Accept HbA1c in mmol/mol from the new lab partner** reads **Fix needed**: the draft forgot the offset, so 48 mmol/mol comes out as 4.4 % instead of 6.5 %." | src/rules.ts:84 | local: the Fail line shows "got 4.4 %, normal"

## Not run

- No hosted demo answered (404). Try it steps were run on a local server with Chromium. Docker image not built.

## Pictures

pending

## Unsure

- docs/screenshot.png is the old picture and is no longer linked.
