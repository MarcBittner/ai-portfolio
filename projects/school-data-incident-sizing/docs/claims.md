# Claims

- "One query defines each number." | src/schooldata/pipeline.py:82 | read metric_values() and impact()
- "A failed check holds all three figures." | src/schooldata/pipeline.py:139 | live /api/load: all three held for each fault
- "Damage is measured by fixing the load." | src/schooldata/pipeline.py:99 | live /api/load
- "The checks cover three kinds of fault." | src/schooldata/pipeline.py:30 | pytest: each fault fails its own check
- "Three numbers, marked as published today or held from yesterday" | src/schooldata/pipeline.py:139 | local page
- "Without the check it would have read 648 instead of 515." | src/schooldata/pipeline.py:139 | live /api/load: unchecked 648, corrected 515
- "It names the renamed code, 279 bad rows at 3 schools and 133 families who would have been called for no reason." | src/schooldata/pipeline.py:99 | live /api/load
- "Attendance without the check would have read 105.03%." | src/schooldata/pipeline.py:99 | live /api/load?incident=resend
- "The alert shows 15 students who need a call and would have been missed." | src/schooldata/pipeline.py:99 | live /api/load?incident=missing_file
- "**Data:** 1,800 students, 12 schools and 20 school days, built the same way on each run." | src/schooldata/sql/seed.sql:11 | read seed.sql: range(1, 1801), 12 schools, 20 days

## Not run

- The live page did not finish loading in the headless browser, though plain requests to it answered. The five steps were run with a browser on a local copy, and the same numbers were read from the live API. The Run it commands were run in a copy (9 tests passed).

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
