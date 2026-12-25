# Claims behind the README

- "Bank pay has to repeat." | src/main/java/advance/Income.java:25 | GET /api/members/M-1002 shows NOT_FOUND with two deposits; M-1006 transfers give NOT_FOUND
- "A decision is a list of checks." | src/main/java/advance/Policy.java:25 | GET /api/members for M-1001 to M-1006: four checks each with measured and needed
- "One member holds one advance." | src/main/resources/db/migration/V1__schema.sql:30 | posted two advances for M-1001 with keys a, a, b: 200, 200, 409
- "A rule is replayed and split." | src/main/java/advance/Experiment.java:25 | ran the test at 1,100 dollars: 303 members in each half, 95% range shown
- "Lists members who wrote in, with each case's checks and reply" | src/main/java/advance/Api.java:52 | GET /api/inbox returned M-1001 to M-1006
- "Runs a new rule over the invented members and compares it with the live one" | src/main/java/advance/Api.java:96 | pressed Run test on the live page
- "Data:** 6 members written by hand and 600 generated from a fixed seed, with the date fixed at 2026-03-16." | src/main/java/advance/Seed.java:11 | replay table shows 606 members
- "The member is now approved for $125 and the reply is rewritten." | src/main/java/advance/SimulatedPayroll.java:13 | pressed on the live page: Approved for $125, repaid 2026-03-21

- "Press the button that reads "Send $125"; it changes to "$125 sent"." | src/main/java/advance/SimulatedPayroll.java:13 | pressed on the live page: the button read $125 sent

## Not run

- Docker build: not printed in the README.
- gradle test and gradle bootRun were run with a scratchpad init script that fetches from a public mirror of Maven Central, because Maven Central answered 429. 11 Java tests and 2 Vitest tests passed. npm test, npm ci and npm run build ran as printed.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
