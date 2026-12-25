# Claims in the README

- "The server refuses a move the rules do not allow." | src/server.ts:110 | live: training to active refused with checklist_incomplete; npm test covers illegal_transition
- "A move must be the next step, with the checklist items that step needs." | src/rules.ts:3 | npm test; live Try it steps 1 and 2
- "Limit: items are checked at the move, so clearing one on an active site leaves it active and bookable." | src/server.ts:109 | local: cleared irb_approved on active site 1, then a booking got 201
- "Site changes are checked against a version." | src/server.ts:107 | live "edit from another tab" then a change: version_conflict
- "Moves and checklist ticks send the site version in `If-Match`, and the change is refused when it does not match the current one." | src/server.ts:49 | npm test
- "A booking key is remembered." | src/server.ts:147 | live: same key twice gave 201 then 200 replayed
- "After a booking succeeds, its `Idempotency-Key` sent again with the same details returns the first visit; another site or date is refused." | src/server.ts:155 | npm test
- "Limit: with the key box empty, the page makes a new key for each press." | web/app.tsx:148 | read the Book visit handler
- "Booking checks the day's capacity under a row lock." | src/server.ts:157 | npm test: 8 concurrent bookings gave 2 created; live day_full
- "Limit: it counts visits, not people, so one participant can hold two places." | src/server.ts:160 | live: P-1042 booked twice on one day with two keys
- "Lists sites eight at a time with their status, checklist and next move" | web/app.tsx:43 | live page showed sites in pages with "Load more"
- "The API gives the viewer token a 403 on writes, but the page's **edit from another tab** button sends the coordinator token." | web/app.tsx:87 | live: viewer booking answered forbidden; second reader ran the button as viewer

## Not run

- Try it steps were run on the live demo.
- The app was not run against a PostgreSQL server here; local runs used PGlite. The Dockerfile and the deploy template were not run.

## Pictures

pending

## Unsure

