# Claims

- "The database decides what applies." | src/main/resources/schema.sql:61 | replay ordered: 0 wrong; DeskTest concurrent delivery passed
- "A message the app can read, for a known extension, goes to one PL/pgSQL function." | src/main/java/demo/cc/Desk.java:47 | read apply(): replay and both POST routes call it
- "Within one call, older news loses." | src/main/resources/schema.sql:82 | DeskTest anEndedCallStaysEndedAndResendsAreIgnored passed
- "In ordered mode an older message does not change a newer state, and an ended call stays ended." | src/main/resources/schema.sql:82 | same test
- "Among open calls the screen shows the one changed last, so a late message for an older call that never ended can still take the screen." | src/main/java/demo/cc/Desk.java:110 | posted call A connected, B alerting later, then A held in between: screen pop showed A, marked stale
- "A resend is applied once." | src/main/resources/schema.sql:71 | posted the same message twice: applied then duplicate
- "A third platform also needs its own route, and the agents table lists the platforms it allows." | src/main/resources/schema.sql:6 | read the CHECK on agents.platform
- "The report's index carries its columns." | src/main/java/demo/cc/Desk.java:143 | Add index: plan read Index Only Scan, locally and on the live page
- "Reports on the billing queue's recent call history, with and without an index" | src/main/java/demo/cc/Desk.java:18 | Run report
- "Plays one set of messages for eight agents, either way" | src/main/java/demo/cc/Shift.java:19 | replay both ways
- "Press Replay shift: ordered by event time." | src/main/java/demo/cc/Desk.java:53 | live page
- "The same kind of traffic now leaves 0 of 8 desktops wrong, and a line counts the resends and late messages ignored." | src/main/java/demo/cc/Desk.java:56 | live page: 0 of 8
- "The start seeds 250,000 history rows, and replays add more." | src/main/resources/schema.sql:128 | report showed about 250,000 calls
- "Needs JDK 21, Gradle and PostgreSQL 16." | build.gradle.kts:9 | gradle test bootJar against PostgreSQL 16
- "The page is then at http://localhost:8080." | Dockerfile:14 | default port

- "Many unreadable messages and unknown extensions get 400, but some bad input ends in a server error." | src/main/java/demo/cc/Api.java:82 | posted null, {}, x and an XML stub: 400

## Not run

- The commands ran with the default database address, a Maven Central mirror set by an extra init script, and a test port.
- The Try it steps were clicked through on the live address.
- The Docker build was not run.

## Pictures

Pending.

## Unsure

Nothing.
