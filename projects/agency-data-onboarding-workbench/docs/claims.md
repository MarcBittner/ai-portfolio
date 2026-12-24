# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "A new agency is a settings change." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:31 | Both sample files go through the same normalize() with different settings. Two buttons on the page change the multiplier and an ID column, and the result changed with no code edit.
- "An unknown status code becomes a finding." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:52 | Removed INC from the code list of the first agency: three new findings, and those people count as UNMAPPED. The record is still in the list.
- "Repeated records are grouped, with their sources kept." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:66 | The 12 record numbers are all present in the 8 people. Break attempts: "Okafur" for one record gave 9 people; a different record given the same name and birth date was joined. The README names both.
- "The release estimate shows its assumption." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:117 | The page prints the assumption under the list. Sample: Joon Park, 2 months.
- "A file that does not match its settings is stopped." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:35 | Wrong ID column: blocker finding, 7 rows in instead of 12. Break attempt: wrong last name column gave HTTP 500, so the README says so.
- "Twelve rows from two agencies become eight people, with three groups of repeated records and four findings." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:114 | Pressed the button: 12 rows in, 8 distinct people, 3 duplicate groups, 4 findings.
- "The list of people near release grows from one name to two." | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:46 | Pressed the button: Joon Park, then Daniel Okafor and Joon Park.
- "Lists each value the app could not read, with file, row and record" | projects/agency-data-onboarding-workbench/src/onboard/pipeline.py:56 | Four kinds of value are checked: birth date, start date, status, sentence length. An unreadable place is left empty without a finding because it is free text.

## Not run

- The live address: this session's network refuses the host. Steps 1 to 4 were done on a local copy in a real browser. Step 5 was done by sending edited files to /api/run, which is what the button does.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
