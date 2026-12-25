# Claims

Checked with Node 22: `npm test` (8 of 8 pass) and a Chromium walk of the live address.

- "The change and its event are saved together." | src/desk.ts:80 | test "rejected changes leave no event behind"
- "The game row, the event and the outbox row share one database transaction." | src/desk.ts:109 | read the code
- "A broken provider delays its own channel." | src/desk.ts:177 | live: email and text sent while push retried
- "Each service has its own delivery row, and one that keeps failing is set aside for replay." | src/desk.ts:196 | live: push dead at attempt 4, then replayed
- "A repeated delivery sends no second message." | src/schema.sql:27 | live: Deliver every event again, count stayed 60
- "A unique key on event and person refuses the duplicate." | src/schema.sql:27 | same
- "An overtaken change is not sent." | src/desk.ts:155 | test "a retry of an overtaken change is not sent"
- "A notice checks the game's version first, so a late retry of an older time is dropped." | src/desk.ts:154 | same test
- "Five services handle the change and 30 messages go to the two teams." | src/desk.ts:8 | live walk
- "**Data:** 16 teams of 15 members and 8 games." | src/desk.ts:55 | read the code
- "Each browser session gets its own database, and the least recently used is dropped past 100." | src/server.ts:9 | test "the HTTP API keeps each session to itself"; drop read in code
- "A session stops taking changes once it holds 200 events." | src/desk.ts:11 | read the code
- "Every action except reset refuses a body over 2000 characters." | src/server.ts:25 | read the code

## Not run

- `docker build`: not run, images are not built here.

## Pictures

- pending

## Unsure

- none
