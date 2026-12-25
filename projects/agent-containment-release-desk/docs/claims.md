# Claims for review

## Bold claims

- "A change that fails a check is not released." | src/ops_desk/gate.py:110 | local server: CH-2 in the app showed "blocked" and no release button; release of CH-2 by API answered 409 (tests/test_api.py); CH-3 and CH-5 were blocked on satisfaction or containment
- "A staged release can roll back." | src/ops_desk/gate.py:124 | released CH-4 with the regression box ticked: held at 5%, rolled back at 25% with both rules listed, live version unchanged
- "The dispute workflow stops at a person." | src/ops_desk/workflows.py:80 | ran CD-201 in the app: last step "waiting for approval"; decide before a run answered 409; after Approve the audit line read "approved by person"
- "A target is a range with its assumption." | src/ops_desk/metrics.py:68 | printed all journeys: ranges as described, the four policy journeys had no range and value 0

## Numbers

- "It steps through 5%, 25% and 100% and stops when satisfaction is under 4.0 or the share closed drops more than three points." | src/ops_desk/gate.py:92 | read STAGES and ROLLBACK; containment_drop is 0.03
- "The checks are overall share closed by the agent (a fall of more than one point fails), satisfaction on each channel (an average, rounded to two decimals, under 4.0 fails) and money moved or accounts closed without a person." | src/ops_desk/gate.py:8 | MAX_CONTAINMENT_DROP is 0.01; CSAT_FLOOR is 4.0
- "A table of manual processes, eight runnable dispute cases, and modelled savings" | src/ops_desk/workflows.py:36 | counted the eight entries of CASES
- "The range runs from today's share to today's share plus 60% of the handoffs that policy does not require, both rounded to whole percents." | src/ops_desk/metrics.py:68 | read the target line; the ceiling caps it

## Not run

- Try it steps 1 to 4 on the live address: the session's network refuses the host. They were run in Chromium against a local server, and all matched.
- Python 3.11 itself: tests and server ran on Python 3.13.
- A real model endpoint: none was available.

## Pictures

- pending

## Unsure

- None.
