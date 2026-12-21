# rental-listing-manager

A property-management partner needs to put rental units in front of renters and keep them accurate: add a building, create units, publish them, pause or mark them rented, upload a spreadsheet of fifty at once. This demo is that service and its screen. It is a Kotlin REST API over a relational schema, a React and TypeScript front end, and a small review gate for changes written with an AI assistant.

**Live:** https://rental-listing-manager-demo.tanglement.ai (always on; made-up buildings, rents and people, no sign-in).

## Try it in three minutes

1. **Publish a draft.** On *Listings*, open unit 201 (*Studio*, a draft) and press **Publish**. The service refuses with a list of what a renter needs (headline length, description, and so on) and the form marks those fields. Set the headline to *Bright studio near the waterfront*, **Save changes**, then **Publish**. The history below the form records each step.
2. **Two editors.** Edit a listing in two browser tabs and save in both. The second save is refused with a stale-version message instead of overwriting the first.
3. **Two partners.** Switch *Signed in as* to the other manager. None of the first partner's units are visible, and calling one by id returns 404.
4. **Bulk import.** On *Bulk import*, press **Import**: one row is created, one is rejected for a duplicate unit number, one for a bad number. Press it again with the same key: the answer is a replay and nothing is created twice.
5. **AI change review.** On *AI change review*, run the review on the first draft of a model-written change (raise rents across a building) and then on the revised version. The first draft collects five findings; the revision passes.

## Why it is built this way

- **Scope in the query, not after it.** The partner comes from the API key and is part of each SQL statement.
- **Optimistic locking.** A version column and `UPDATE ... WHERE version = ?`; the browser sends the version it read in `If-Match`.
- **A small state machine.** Draft, published, paused and rented are named actions with allowed source states, each writing a history row.
- **Two levels of validation.** A draft may be half-filled; publishing enforces what a renter needs. Errors name the field.
- **Imports that survive retries.** An `Idempotency-Key` stores the result; bad rows are rejected one by one.
- **AI where it helps, code where it must be right.** The review checks (tenant scope, version check, bound parameters, reads inside loops, a test in the same change) are plain code. A model only writes the short note for the author, labelled with the tier that answered; when none answers the page says so.

## Technical details

- Kotlin on the JDK's built-in HTTP server, JDBC against an in-memory H2 database (plain SQL, foreign keys, unique constraints, so it moves to a server database unchanged), Jackson for JSON.
- Tables: `partner`, `property`, `listing`, `listing_event`, `import_run`.
- Endpoints (header `X-Api-Key`): `GET/POST /api/properties`, `GET/POST /api/listings`, `GET/PUT /api/listings/{id}` (`If-Match`), `POST /api/listings/{id}/{publish|pause|rent|reopen}`, `GET /api/listings/{id}/events`, `POST /api/listings/import` (`Idempotency-Key`, CSV body), `GET /health`.
- Review gate: `GET /api/review/cases`, `POST /api/review`. The model note goes through the shared gateway (`LLM_GATEWAY_URL`).
- Front end: React 18 and TypeScript, bundled with esbuild into the service's static files.
- Tests (`gradle test`): partner isolation, filters and paging, duplicate units, stale edits, publish rules, state machine, history, idempotent import, review findings.
