# Claims

- "A model value is matched against the request before use." | src/intent.ts:105 | node: merge() with proposed budget 5, region europe-west1 and environments dev kept the parser values and listed them as rejected
- "The limit: these are plain text matches, so a model can pick another piece of the text as the service name, which goes into the programs, or a wrong short region." | src/intent.ts:73 | second reader: a stub model region "us" was found inside "customer" and used; read supported()
- "Programs are written by a small emitter and read back before approval." | src/plan.ts:7 | npm test; Chromium: 3 programs checked, 29 program rules and 9 probes pass
- "Apply waits for approval." | src/audit.ts:49 | Chromium: apply before approve was refused; blocked change had both buttons disabled
- "The server refuses to apply a change that is not approved, and a blocked change cannot be approved." | src/audit.ts:42 | same run; read approve()
- "An incident note's digits are compared with the facts." | src/note.ts:23 | npm test grounded case; second reader: ".1 times" passed against facts holding 1h
- "Forbidden asks are matched by patterns." | src/intent.ts:30 | curl: the sample risky request blocked; "without approval" passed all gates (second reader)
- "A capital one-letter name right after a word such as \"Add\" gives an internal error." | src/pulumi.ts:222 | curl: "Add X to the platform in prod" answered internal error
- "Five incident shapes, each judged as page, ticket or no alert, with a note" | src/burn.ts:15 | Chromium: two pages, one ticket, two no alert
- "Runs eight hand-labelled requests and the five incidents without a model" | src/evalset.ts:5 | npm run eval: 8 programs clean of 8, PASS
- "A table shows each value read from your text, and six gates pass." | src/gates.ts:28 | Chromium: six pass
- "The log has three entries and reads \"hash chain verified\"." | src/audit.ts:25 | Chromium: entries 1 to 3, hash chain verified
- "State lives in memory for 200 sessions." | src/audit.ts:4 | read Store
- "16 tests cover the parser, gates, generated programs, guardrail probes, approval order and alerts." | tests/core.test.ts:19 | npm test: 16 pass

## Not run

- The live address: this session's network does not allow it. The Try it steps were done in Chromium on a local build.
- A real model and a real Google Cloud project: not used.

## Pictures

Pending.

## Unsure

None.
