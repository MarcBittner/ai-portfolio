# Claims checked

- "Pages are compared by rendering both component sets." | src/render/parity.tsx:1 | live step 3: leaving out Theme failed the styling classes comparison; npm test
- "Record ids come from the source." | src/shared/route.ts:8 | live step 5: second import 0 created, 12 unchanged
- "A person decides what the source does not settle." | src/migrate/mapping.ts:15 | live steps 1 and 2: each needed a choice
- "That covers a choice list, a dead link, missing alt text and a missing French version." | src/migrate/transform.ts:100 | live step 2
- "The server refuses an import while a check fails." | src/app.ts:50 | posted empty decisions to /api/import and /api/export: 409
- "1 of 6 checks passing and 2 of 6 pages matching" | src/migrate/run.tsx:1 | live step 1
- "The first run creates 12 records, the second changes none." | src/migrate/run.tsx:1 | live step 5
- "Six checks with the problems found, and choices for those a person can decide" | src/migrate/run.tsx:1 | live Dry run tab

## Not run

Every Try it step was run on the live address. npm ci, npm test, npm run build and npm start were run.

## Pictures

Pending.

## Unsure

Nothing.
