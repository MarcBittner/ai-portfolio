# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium.

- "An edit made from an old version is refused. The request must name the version it read in `If-Match`. An old one gets 409 and a missing one gets 428. The limit: this holds inside one server process, because entries live in its memory." | src/store.js:44 | local: step 3 answers 409. Three edits sent at once with version 1: one 200, two 409. Probe "Edit without a version is refused (428)" passes
- "The witness must be someone other than the author. The server compares the two names. The limit: a colleague who edited the entry can still witness it, and names come from request headers without a sign-in." | src/store.js:55 | local: step 4 answers 403. Broken on purpose: bob edited an entry by alice, then witnessed it with 200, which is the stated limit
- "A witnessed entry is locked. Later edits get 423, so a correction is a new entry. The limit: the new entry is not linked to the old one." | src/store.js:42 | local: step 6 answers 423. src/store.js has no field that links entries
- "A changed audit row breaks the chain. Each row stores a hash that includes the row before it, so checking finds an edited row. The limit: removing the newest rows, or recomputing the whole chain, goes unnoticed." | src/audit.js:24 | local: step 8 answers ok false, brokenAt 1. On AuditLog directly: middle row deleted, found; last row removed, ok true; all hashes recomputed, ok true, the stated limits
- "Each lab has its own entries and audit log. A request for another lab's entry gets 404. The limit: a caller who sends that lab's name in the header is treated as a member." | src/app.js:11 | probe "A second lab cannot read the first lab's entry" passes. A request as mallory with the same X-Lab value listed the entries, the stated limit
- "The server runs 12 attacks against fresh copies of the API, and the page lists each result." | src/review.js:66 | local: "12 of 12 attacks held". 11 entries in PROBES plus the flood test
- "`node:test`, 12 tests" | tests/store.test.js:15 | npm test on Node 20.20.2: tests 12, pass 12
- "On Node 22 the app starts, but the test command and the Run test suite button fail, because that version does not accept a folder there." | package.json:9 | npm test on Node 22.24.0: Cannot find module .../tests. The button runs the same arguments, src/review.js line 116
- "A request body over 32 KB gets 413." | src/app.js:4 | probe "Oversized request body is cut off (413)" passes

## Not run

- The live address. The five steps were walked locally on Node 20.
- The Dockerfile: no Docker daemon here.
- **Run test suite** on Node 22: read from the code, the same command failed in the shell.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

- No sentence is left open.
