# Claims

- "A restart is simulated." | src/main/java/dev/loaddesk/Ingest.java:62 | gradle test passed; live: 3,000 redelivered in the large design
- "Repeats are refused by a database key." | src/main/resources/schema.sql:2 | live: Skip repeats on, counted twice 0
- "A bad message can be set aside." | src/main/java/dev/loaddesk/Ingest.java:51 | live: parking on, parked 3; off, 1,498 stuck
- "Capacity is a sizing rule, not a benchmark." | src/main/java/dev/loaddesk/Readiness.java:9 | read Readiness; page note shows the same rule
- "Each write is assumed to take 4 ms plus 0.2 ms per row." | src/main/java/dev/loaddesk/Readiness.java:9 | read Readiness
- "It reads **Not ready to launch** and all three checks fail: too little capacity, 3 readings counted twice and 1,498 stuck behind unreadable messages." | src/main/java/dev/loaddesk/Ingest.java:28 | live walk
- "The three programs read **Not tested**." | src/main/java/dev/loaddesk/Program.java:16 | live walk
- "Three client programs with pilot and launch fleet sizes and a status" | src/main/java/dev/loaddesk/Program.java:16 | live walk
- "Sends a sample through the log into PostgreSQL and judges three checks" | src/main/java/dev/loaddesk/Readiness.java:28 | live walk
- "Sample: one run sends 3,000 readings from 300 devices, 3 of them unreadable." | src/main/java/dev/loaddesk/Ingest.java:11 | live: sample sent 3,000, parked 3

## Not run

- `docker build`: images are not built on this machine.
- `gradle test` and `gradle bootRun` ran with Gradle 8.10 and a local PostgreSQL; 8 tests passed.

## Pictures

pending

## Unsure

none
