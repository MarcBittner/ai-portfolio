# Claims

- "The first figure reads 5 of 8 tube sheets held at revision B." | src/seed.ts:56 | live address: "5 of 8"
- "It passes revision A, fails revision B and is marked rework." | tests/engineering.test.ts:56 | live: TS-1045 row
- "It lists the changed callouts and the held serial numbers." | src/note.ts:18 | live: model draft accepted, both changed callouts and five serials
- "Two rows are accepted, two are rejected with a reason, and TS-1045 now passes." | src/ingest.ts:5 | live: "2 accepted (0 new, 2 changed), 2 rejected"
- "The groove callout no longer shows as changed, and no part is faulted for its groove." | src/engineering.ts:35 | live after editing the callout: groove row equal, no groove finding
- "It takes no part in the decisions." | src/analyze.ts:8 | read: analyze calls no model
- "The decisions are arithmetic on drawing limits." | src/engineering.ts:50 | read judge and disposition; `npm test` passed
- "Limit: a feature with no reading is not judged." | src/engineering.ts:56 | read disposition: loops over readings only
- "A model draft is checked for held serials and new limits." | src/note.ts:36 | read checkDraft; test drops a serial and is rejected
- "Limit: each is looked for as text anywhere in the draft, and a change below two decimals is not seen." | src/note.ts:37 | second reader: drafts through a mock gateway
- "A made-up serial number rejects the draft." | src/note.ts:43 | test with TS-7777
- "Limit: only the form `TS-` followed by three or more digits is looked for." | src/note.ts:43 | read the pattern
- "With no model the template is the note." | src/note.ts:49 | test: source "template"
- "Needs Node 22 and a PostgreSQL database you can spare: each start drops and recreates the tables `drawings`, `parts`, `measurements` and `runs`." | src/main.ts:6 | read main and schema.sql
- "Readings:** CSV. Sending the same file twice changes nothing." | src/store.ts:60 | API test: second send updated 0
- "A value in inches written as a bare number is accepted as millimetres." | src/ingest.ts:16 | read the range check: 0 to 1000
- "The sample revision B leaves one wall under the limit." | src/geometry.ts:47 | live: "1 ligaments under 4 mm"
- "Visitors share the data, and anyone can change or reset it." | src/app.ts:36 | read routes: no check of a user
- "Tests:** 13 tests. The 3 API tests need `DATABASE_URL` and are skipped without it." | tests/api.test.ts:9 | `npm test` with PostgreSQL 16: 13 passed


## Not run

- `npm start` and a local server: the Try it steps were run on the live address. `npm ci`, `npm test`, typecheck and `npm run build` were run.
- PostgreSQL 15, which the image uses: tests ran on 16.

## Pictures

Pending. main.webp: after step 1. after.webp: after step 4.

## Unsure

Nothing.
