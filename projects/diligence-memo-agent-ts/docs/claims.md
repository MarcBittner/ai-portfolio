# Claims

- "It reports 12 of 17 terms established and 5 routed to an expert." | lib/terms.ts:51 | live address: "12 of 17 established with a cited page, 5 routed to an expert"
- "Ground rent reads $1,010 and lists the two values it replaced." | lib/corpus.ts:48 | live: $1,010, supersedes $850 (D1), $925 (D2)
- "An extracted value comes with the words it was read from." | lib/extract.ts:96 | live: ground rent highlighted on D3 p.1; `npm test` span test passed
- "Limit: a reviewer's correction is not compared with the page it cites." | app/api/review/route.ts:33 | local build: corrected lease_term to "999 years" citing the email D8 p.1: accepted
- "An unreadable later lease term goes to a person." | lib/extract.ts:122 | live: lease term NOT FOUND, needs expert
- "Limit: the Ask box checks this only for known phrases, so "What is the term of this lease?" is answered with the original lease's 35 years." | lib/ask.ts:39 | local build: POST /api/ask with that question
- "A missing value is not filled in." | lib/extract.ts:105 | live: decommissioning bond question gave no answer and a queue item
- "Limit: a question with a known phrase goes straight to that term, so \"What is the flood insurance capacity?\" is answered \"120 MW\"." | lib/ask.ts:39 | local build: POST /api/ask with that question returned answered, 120 MW
- "Some personal details are replaced before indexing." "Four patterns cover social security numbers, phone numbers, email addresses and account numbers." | lib/redact.ts:2 | read the four patterns; `npm test` PII tests passed
- "Limit: they match set formats only, so a phone number written with spaces passes." | lib/redact.ts:3 | local build and reader inputs
- "Review actions go into a hash-chained log." | lib/store.ts:84 | live: audit entries with "hash chain intact"
- "Limit: it is held in memory, and dropping the newest entries would not be noticed." | lib/store.ts:84 | read the check: it walks links from the first entry only
- "Eval:** 17 terms in the answer key, 13 present and 4 absent." | lib/evalrun.ts:48 | live eval table: Terms sum 17, Expected sum 13

## Not run

- `npm run dev`: not used. `npm ci`, `npm test` (39 passed), typecheck and `npm run build` were run, and the built server was used for API checks.

## Pictures

Pending. main.webp: after step 2. after.webp: eval after Break it: no OCR repair.

## Unsure

Nothing.
