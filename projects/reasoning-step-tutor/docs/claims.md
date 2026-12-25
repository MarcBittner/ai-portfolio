# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "It reads "Solved: x = 11" and suggests what to try next." | src/tutor/checker.py:68 | live demo: Solved: x = 11, suggested next shown
- "**Code marks the lines.** Lines are compared with the one before by exact fractions, until one cannot be read." | src/tutor/checker.py:68 | live demo both samples; pytest 23 passed
- "**Mistakes come from known slips.** Code tries a few common errors against your line." | src/tutor/checker.py:46 | live demo: bracket slip named
- "**A model hint is screened.** A hint with no question mark, or one that trips the length or answer checks, is not shown." | src/tutor/hints.py:28 | live demo: model question shown; read in code
- "**Roles are checked on the server.** A student token cannot open the class board." | src/tutor/auth.py:12 | live demo: HTTP 403
- "A skill starts at 0.5. Solving a problem raises its listed skills by 0.15 of the gap to 1, and the first mistake in a check lowers its skill by 0.2 of its value, rounded to four places." | src/tutor/store.py:82 | read in code; live demo mastery rose after solving

## Not run

None.

## Pictures

Pending: added later by a script.

## Unsure

None.
