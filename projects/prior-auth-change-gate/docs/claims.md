# Claims

- "Review level follows harm, not size." | src/authgate/changes.py:81 | live: PA-412 tagged Always verify, PA-423 Trust with a light review
- "Decision and code changes are checked against hand-checked answers." | src/authgate/changes.py:127 | live: PA-412 blocked, 2 of 10 cases wrong; RA-198 blocked, 3 of 6
- "The code lookup is checked in one process." | src/authgate/changes.py:138 | live: RA-198 blocked, 3 of 6 wrong
- "The policy replay states its assumptions." | src/authgate/static/index.html:1 | live: the Assumed line is shown under the table
- "Member M-1001, at exactly six weeks, goes from approve to deny, and the forecast denial rate rises from 38.4% to 43.5%." | src/authgate/logic.py:19 | live: pressed Run required checks on PA-412
- "It is blocked because the log now holds the member ID, name and date of birth." | src/authgate/changes.py:143 | live: PA-420 showed the three findings
- "It passes, and the forecast shows 0 answers changed." | src/authgate/logic.py:39 | live: PA-421 Passed, 0 answers change
- "In the "Your policy" row, Defects escaped goes from 4 to 12 and the decision note changes." | src/authgate/policy.py:40 | live: unticked golden cases, 4 became 12
- "Tick it again and set Person reviews changes over to 0." | src/authgate/policy.py:42 | live: hours went from 55.8 to 94
- "Choose PA-412, "Simplify the six-week therapy rule", and press Run required checks." | src/authgate/changes.py:10 | live: done
- "Choose PA-420, "Log the full request to help debugging", and run the checks." | src/authgate/changes.py:34 | live: done
- "Choose PA-421, "Tidy up the decision rule", and run the checks." | src/authgate/changes.py:42 | live: done

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy with the virtual environment made by uv, because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
