# What backs the README

The sentence, the place in the code, what was run.

- "All 240 records were copied, but 65 differ." | src/test/java/switchdesk/DeskTest.java:47 | `gradle test`; by hand: 17 dates + 12 codes + 14 titles + 26 text files + 2 damaged = 71, less 6 records counted twice (9, 126, 144, 153, 162, 171)
- "Four rules change and two damaged files are left." | src/test/java/switchdesk/DeskTest.java:76 | `gradle test`; the Try it steps in a browser at 1360 and 390 px
- "One with wrong rules, one ready to move, one whose copy stopped after 40 of 60 records" | src/test/java/switchdesk/DeskTest.java:52 | `gradle test`
- "It knows no loading rule, so a wrong rule cannot hide its own mistakes." | src/main/java/switchdesk/Compare.java:25 | read the class: it takes two answers and imports no rule; `gradle test`, CompareTest
- "A fault outside these fields stays unseen." | src/main/java/switchdesk/Compare.java:25 | read the method: access, date and title, and the checksum in its callers
- "`Advisor` tries each single rule change on every record." | src/main/java/switchdesk/Advisor.java:34 | `gradle test`, everyRuleChangeIsMeasuredOnEveryRecord
- ""Every year is 19xx" repairs 11 of 17 wrong dates." | src/test/java/switchdesk/DeskTest.java:62 | `gradle test`; by hand: 17 records are from 1898 to 1929, the 6 before 1900 stay wrong
- "Opening every 75-year record repairs 4 and wrongly opens 6, so the button for harmless rules leaves it out." | src/test/java/switchdesk/DeskTest.java:68 | `gradle test`; by hand: 1899, 1904, 1919 and 1927 are open by now, the six from 1958 on are closed until at least 2034
- "The switch carries over late edits, compares every record again, and only then changes who answers." | src/main/java/switchdesk/Desk.java:404 | `gradle test`, theCheckInsideTheSwitchStopsAnEditThatWouldOpenARecord; the Try it steps in a browser at 1360 and 390 px
- "The way back stays shut while a note is open or the old system takes no edits." | src/test/java/switchdesk/DeskTest.java:251 | `gradle test`; pressed Go back in both states in a browser
- "Accepting it does not hide a second change." | src/test/java/switchdesk/DeskTest.java:94 | `gradle test`
- "Two exports alone cannot show this difference." | src/main/java/switchdesk/ExportCheck.java:22 | compared the sample exports: 27 changed files there, 26 changed and 1 more damaged before the move on the main page
- "The same comparison for two CSV exports you paste or open" | src/test/java/switchdesk/ApiTest.java:73 | `gradle test`; pasted, opened and wrong files in a browser
- "Exports up to 5,000 records and 2 MB per request, 200 actions per sample, 12 samples in memory at once." | src/test/java/switchdesk/ExportCheckTest.java:46 | `gradle test` for the records and the 2 MB; 16 visitors at once with 256 MB: the oldest samples were closed and could be opened again
- "Accessibility: a test runs axe-core on the main screen's markup for WCAG 2.1 A and AA, without colour contrast." | web/src/app/app.spec.ts:58 | `npm test`; axe-core with contrast also ran by hand in Chromium on three states, no fault
- "It is not a Section 508 audit." | web/src/app/app.spec.ts:58 | a limit, not a claim
- "Tests: planted faults, the stopped copy, the refused switch, the refused ways back, and four people editing during repeated switches." | src/test/java/switchdesk/DeskTest.java:221 | `gradle test`
