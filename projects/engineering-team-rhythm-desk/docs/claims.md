# Claims checked for the README

- "A change needs two signatures." | src/rhythm/engine.py:22 | signed the intake change as CTO only, still "needs sign-off"; then as Dana, agreed
- "It counts as agreed when both the CTO and the lead of its area have signed, and the server refuses a signature under another name." | src/rhythm/api.py:55 | pytest test_wrong_signer_rejected: 422
- "Practices that work are shown too." | src/rhythm/engine.py:28 | read the practice table on each team in the app
- "The limit: the note says the area's practices are all worth keeping even where none were recorded." | src/rhythm/engine.py:28 | on the third team the ui and support changes carry the note and those areas have no practice
- "Three changes at a time is advice." | src/rhythm/engine.py:31 | third team: five agreed, headline says queue 2
- "Plan trust comes from delivery." | src/rhythm/engine.py:70 | read the section on all three teams
- "Each of the last four cycles must reach 80 percent of its commitment, the next plan must fit capacity, and the gaps between planning sessions may differ by 3 days at most." | src/rhythm/engine.py:68 | pytest test_plan_trust and test_irregular_planning_is_not_a_cadence
- "The safe commitment is capacity times the median delivered share of all six cycles, and the advice names no more than the plan." | src/rhythm/engine.py:64 | first team: capacity 44, median 76 percent, "Commit 33 points"
- "In section 2, five people are overdue a one-on-one." | src/rhythm/data.py:30 | counted five overdue rows after reset

## Not run

- The Try it steps were run with a headless browser on the live address.
- Run it was run on a copy of the folder with Python 3.13 and port 8085, not 3.11 and 8080.

## Pictures

pending

## Unsure

None.
