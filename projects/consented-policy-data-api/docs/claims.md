# Claims

- "Leave the auto lender and Jordan Sample selected and press Call the API." | src/db.ts:61 | live page: 3 of 14 fields
- "The page shows 3 of 14 fields shared." | public/index.html:105 | live page
- "The page shows 0 of 14 fields." | src/db.ts:36 | live page after Revoke; npm test
- "The database decides which fields a read returns." | src/db.ts:36 | npm test (consent row naming all fields); node script: owner query returned 14 rows
- "The database owner sees all 14 fields." | src/db.ts:35 | node script: 14 rows
- "The model proposes and code cuts." | src/scope.ts:66 | live page refused date_of_birth and claims_history; node script: parseFields counted a negated name
- "A policy read is logged in the same transaction." | src/api.ts:49 | read the code; npm test counts log entries. The failing-write branch was not forced
- "The log is a hash chain." | src/api.ts:108 | live page broke the chain; node script: deleting the newest row left it intact
- "Tests: 9 tests, including one where a consent row names every field and each business still gets only its own list." | test/app.test.ts:31 | npm test: 9 pass

## Not run

- No local run with a model. The model step was run on the live page.
- A failing log write was not forced.

## Pictures

pending

## Unsure

- none
