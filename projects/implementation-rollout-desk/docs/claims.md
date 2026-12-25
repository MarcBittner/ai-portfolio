# Claims

- "Status comes from one written rule." | src/rolldesk/engine.py:32 | Printed status and score for the four rollouts: 6 red, 5 red, 4 amber, 0 green.
- "Work outside the standard setup is named." | src/rolldesk/engine.py:28 | Pressed the State DOT card: district roll-up report and SSO listed.
- "Each import problem comes with a fix." | src/rolldesk/engine.py:110 | Ran the sample file: five issues, each with a fix.
- "Limit: overlapping layers, negative depths and a final depth that is not a number are not reported, and an empty CSV is reported as safe." | src/rolldesk/engine.py:147 | check_import on overlapping layers, depths -3 to -1, a final depth abc and an empty string: no issue.
- "A milestone finished late is left out, and the closing recommendation is fixed text." | src/rolldesk/engine.py:85 | Compared the notes with the slipped lists in the printed assessments.
- "The customer update is built from the record." | src/rolldesk/engine.py:69 | Drafted the State DOT note.
- "Nothing is imported anywhere." | src/rolldesk/api.py:51 | Read the endpoint: it returns the check result only.
- "a file you paste is sent to the server, checked in memory and not saved by the app" | src/rolldesk/api.py:51 | Read the code: no write call.
- "Both shares are rounded to whole percentages, and spending more than 15 points ahead of milestones adds 2." | src/rolldesk/engine.py:27 | read the rounding and comparison
- "`pytest -q` runs six tests." | tests/test_engine.py:10 | pytest -q in a fresh environment: 1 failed, 5 passed
- "One fails as written: it expects an overdue milestone for State DOT, which the fixed date does not make overdue." | tests/test_engine.py:16 | same run: the State DOT test raises IndexError

## Not run

- All Try it steps on the live address: this network refuses the host. Run on a local server with a headless browser.

## Pictures

Pending. A script adds them.

## Unsure

None.
