# Claims

- "A model value is checked against the request." | src/intent.ts:61 | read supported() and merge(); npm test; live plan showed values read by model
- "The programs are built by code and then read back." | src/review.ts:49 | npm test, incl. the unsafe-program test; live review table showed pass rows
- "Apply needs an approval first." | src/audit.ts:44 | local: apply before approve gave "apply refused"; approve on blocked change gave "cannot approve a blocked change"
- "A note's numbers are compared with the facts." | src/llm.ts:34 | npm test (grounded test); read write() in src/note.ts
- "A blocked change cannot be approved." | src/audit.ts:36 | local POST approve on a blocked change answered 409
- "Sessions: the server keeps the 200 most recently used." | src/audit.ts:4 | read Store.get

## Not run

- Model-backed note rejection on the live address: not forced.

## Pictures

Pending.
