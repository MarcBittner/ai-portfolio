# Claims

- "The checks are plain SQL you can read." | src/main/java/courtcutover/Conversion.java:20 | GET /api/conversion returns each sql string; the page shows it under "Query and sample rows"
- "A person picks each fix." | src/main/java/courtcutover/Conversion.java:74 | clicked the four fix buttons in Chromium: blocking count went 4, 3, 2, 1, ready
- "Totals are written as equations." | src/main/resources/web/index.html:61 | read the totals line before and after the fixes
- "The duplicate balance is worked out as what is left over, so the balance line cannot show a lost cent." | src/main/java/courtcutover/Conversion.java:117 | read the subtraction
- "The notice refuses four cases." | src/main/java/courtcutover/Notices.java:35 | unknown number M26-9999, M26-0017 before the crosswalk, M26-0037: refused; held case covered by CutoverTest with M26-0051
- "Visitors change two numbers, not the rule." | src/main/java/courtcutover/Web.java:53 | only custodyDays and releasedDays are read from the request
- "Each shows its query and up to 5 of the rows it found." | src/main/java/courtcutover/Conversion.java:107 | GET /api/conversion
- "Runs five SQL checks on the old export and offers a fix for four of them" | src/main/java/courtcutover/Conversion.java:18 | four checks have a button label
- "Runs a Groovy rule against a test plan of five cases, with two settings you can change" | src/main/java/courtcutover/Rules.java:20 | "2 of 5 tests pass" at 60 days
- "They look for five known faults, so a different fault passes unseen." | src/main/java/courtcutover/Conversion.java:18 | read the list of checks
- "Until the four blocking faults are fixed, the page says the load is blocked." | src/main/java/courtcutover/Conversion.java:106 | clicked the fixes one by one
- "Data: the export is generated in code, the same way each time: 243 case rows and 94 payments with planted faults." | src/main/java/courtcutover/LegacyExtract.java:19 | totals line shows 243 legacy rows; payments are ids 1 to 94
- "It does not check the other faults, so a notice can print while the load is blocked." | src/main/java/courtcutover/Notices.java:30 | printed M26-0001 with four blocking faults open, and M26-0051 (disposed before filed) after only the crosswalk fix
- "It does not mark a date that is too early, and the notice keeps the shipped settings of 2 and 30 days." | src/main/java/courtcutover/Rules.java:35 | a blank released box (0) passed 5 of 5; notice calls arraignment() with the constants
- "Needs JDK 21 and Gradle." | build.gradle.kts:13 | gradle test jar with JDK 21: seven tests passed
- "The page is then at http://localhost:8080, unless PORT is set." | src/main/java/courtcutover/Web.java:31 | default port
- "seven JUnit tests cover the planted faults, the totals, the test plan, three of the notice refusals and the server" | src/test/java/courtcutover/CutoverTest.java:34 | 7 tests, 0 failures

## Not run

- The live address is refused by this session's network. The Try it steps were clicked through with Playwright on a local copy.
- `gradle test jar` was run on a copy with an init script that points at a Maven Central mirror, because the main one rate limited this machine.
- `java -jar build/libs/app.jar` was run with PORT set to 8731.
- The Docker build was not run.

## Pictures

Pending.

## Unsure

Nothing.
