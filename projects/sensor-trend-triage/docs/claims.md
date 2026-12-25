# Claims

Tests (6) and the app run in a JDK 21 container with PostgreSQL 16; the Try it steps on the live address.

- "**The tests check pages read and rows sent, not milliseconds.**" | src/test/kotlin/triage/TriageTest.kt:30 | ran `gradle test`: passed
- "**A fixed query has to draw the same chart.**" | src/test/kotlin/triage/TriageTest.kt:17 | ran `gradle test`
- "**The three causes differ on purpose.**" | src/main/kotlin/triage/Cases.kt:47 | live: three complaints with different causes
- "**The percentile is a measured time.**" | src/main/kotlin/triage/Load.kt:15 | live: p95 and p99 equalled the slowest
- "Pages read fall from about 2,600 to about 220." | src/main/kotlin/triage/Cases.kt:49 | live: 2,604 then 217
- "About 40,000 rows go to the service to draw 672 points." | src/main/kotlin/triage/Cases.kt:63 | live: 40,320 rows, 672 points
- "**Data:** 691,200 readings, from eight signals, one a minute, for 60 days." | src/main/resources/seed.sql:10 | eight times 1440 times 60
- "Press **With the fix** and it drops to 672." | src/main/kotlin/triage/Cases.kt:63 | live: rows sent fell to 672

## Not run

- `docker run` of the database was done with the same image on a private network, not on port 5432. Gradle ran in a container.

## Pictures

- pending

## Unsure

- None.
