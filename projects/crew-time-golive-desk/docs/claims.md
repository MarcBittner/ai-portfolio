# Claims: crew-time-golive-desk

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (5 passed on both).

- "Go-live waits for clean data." | src/golive/api.py:124 | app: **Mark done** disabled before the check; API: 409 for a step on unchecked data
- "A bad cell or a missing column locks go-live again." | src/golive/api.py:62 | API: finished all steps, then checked without the cost code column, and then set a rate to "abc": ready is false both times
- "The check looks at form, not sense: an hourly rate of 9999 passed." | src/golive/core.py:31 | API: set a rate to 9999: no problems, ready is true
- "Daily overtime is not counted twice." | src/golive/core.py:51 | `test_daily_overtime_is_not_counted_twice`; five days of 9 hours give 5 overtime hours, five of 12 give 20
- "A week of 43.5 hours gives 5.5 overtime hours with the daily rule and 3.5 without it." | src/golive/data.py:30 | app: evidence on T-1041; `core.split_hours([10, 10, 9.5, 8, 6])` gives 38 + 5.5 and 40 + 3.5
- "Only these two rules exist, so double time and rest-day rules are not covered." | src/golive/core.py:60 | read `split_hours` and `pay`: two limits and one factor of 1.5
- "Each fix says what it means for the client." | src/golive/tickets.py:26 | app: three tickets, two options each, a line of effect beside each button
- "The app records the choice and does not recalculate the export." | src/golive/api.py:136 | API: evidence of T-1041 is the same before and after the fix
- "Automated help says when it has no answer." | src/golive/core.py:72 | app: "No article matched" before publishing; API: "password" alone and a question about pizza get no article
- "Two words can match by chance: "Does the crew app cost anything per code?" got the article on adding a cost code." | src/golive/core.py:70 | API: that question returned "Add a new cost code"
- "The bad cells in the sample come with a suggested value." | src/golive/core.py:26 | app: five problems, five "Change to" buttons. In other data the value can be useless: a rate of "abc" got an empty one and "1.2.3" got itself
- "A missing or doubled column does not." | src/golive/core.py:15 | app: with Phase not mapped, and with Trade and Site both mapped to Job, one problem was listed and no button
- "In memory, with the samples in `data.py` and `tickets.py`" | src/golive/tickets.py:15 | read both files: the crew sheet, hours and articles are in data.py, the three tickets in tickets.py

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "New client setup with the import problems marked in the spreadsheet": opened the file, it shows five problems and five marked cells.
- `docs/after.webp`, "A ticket with its evidence and two ways to fix it": opened the file, T-1042 shows both.

## Unsure

None.
