# Claims

- "Open the page. Highway braking 4.2 reads "Blocked, 7 open findings"." | src/tracedesk/data.py:36 | read on the live page
- "Its design and test case now show as new findings." | src/tracedesk/rules.py:54 | closed SWR-20 on the live page: DES-20 and TC-20 appeared
- "A link remembers the revision it was checked against. When the upper record moves on, the record directly below is flagged. Limit: records further down are flagged only as each one above them is updated." | src/tracedesk/rules.py:54 | SYS-60 change flagged SWR-60 only; test_updating_a_requirement_makes_its_own_links_suspect
- "A fix needs a cause and an action. The server refuses a fix that leaves either blank, and runs the checks again. Limit: the fix is recorded as done on the invented record; no test or code is run, and one fix can clear a second finding that gets no note." | src/tracedesk/api.py:34 | test_api_needs_cause_and_action
- "A baseline ID needs no open findings. It is made from the build and each record's ID and revision. Limit: it does not cover review names, test results or links." | src/tracedesk/rules.py:189 | test_closing_every_finding_gives_a_baseline
- "The checks are plain rules. The same records and actions give the same findings. Limit: they cover a few gap types, not a whole process standard." | src/tracedesk/rules.py:50 | read the rules; pytest passed
- "The server keeps no visitor records. The page sends your actions and they are replayed on a copy. Limit: reloading the page loses them, and a request takes 60 actions at most." | src/tracedesk/rules.py:147 | read the action list limit in api.py and the page script
- "Checks: missing downward links, untested software requirements, failed or old test results, open anomalies, missing reviews and ASIL C or D self-review of system, software, design and code records, and unconfirmed changes." | src/tracedesk/rules.py:50 | test_planted_gaps_are_found_and_nothing_else
- "Privacy: there is no sign-in. The text you type is sent to the server and returned, not stored by the app." | src/tracedesk/api.py:39 | read all handlers

## Not run
- This session could not reach a live address. A second reader walked all five Try it steps in Chrome on a local copy.
- `docker build`: not printed, not run.
- Try it: run on the live address.

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
