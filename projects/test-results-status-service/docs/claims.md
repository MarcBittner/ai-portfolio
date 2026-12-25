# Claims

- "The server picks the fields for each view." | src/main/java/status/StatusService.java:88 | live page and R1, R2, R4 results
- "A repeated event is recognised by its id." | src/main/resources/schema.sql:13 | live: Send the same event again gave DUPLICATE
- "A lab event moves a case forward, not back." | src/main/java/status/StatusService.java:59 | live: older stage gave STALE; gradle test
- "Each need has a check that runs." | src/main/java/status/Requirements.java:32 | live: R1 to R5 PASS
- "The limit: the checks try a few sample cases, not each possible input." | src/main/java/status/Requirements.java:32 | code read
- "A restart puts the four starting cases back." | src/main/java/status/StatusService.java:27 | code read
- "Press **Send the same event again**. The reply is 200 with DUPLICATE, and nothing moves." | src/main/java/status/Api.java:52 | live page: HTTP 200 DUPLICATE
- "The first reads STALE, the second gets a 422 reply." | src/main/java/status/Api.java:52 | live page: STALE, then HTTP 422
- "202 applied, 200 duplicate or stale, 404 for a short unknown case id sent with a valid stage and a new event id, and 422 for an event the service judges invalid, such as stage 99." | src/main/java/status/Api.java:55 | live page replies; gradle test

## Not run

- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
