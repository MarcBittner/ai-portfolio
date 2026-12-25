# Claims

- "**The headline numbers come from the current records.**" | src/cyble_demo/service.py:117 | changed a finding and claimed a host in the browser: score, coverage and board paragraph changed
- "**Accepting a risk is not counted as a fix.**" | src/cyble_demo/service.py:42 | tests/test_demo.py accepting case: score 90, mean time unchanged
- "**Resetting accounts can close a linked finding.**" | src/cyble_demo/service.py:92 | pressed Force reset through the list: open critical went from 5 to 4 after the seven admin rows
- "**The roadmap ranks by score points per engineer-day.**" | src/cyble_demo/service.py:60 | CTO view showed 1.25, 0.55 and 0.42 points per day in that order
- "**The domain lookup is off unless switched on.**" | src/cyble_demo/ct.py:13 | Look up without the variable: refused with a message; lookup code read, not run live
- "A dial shows a score of 88 out of 100, grade B, beside counts of hosts, expiring certificates, leaked logins and open findings." | src/cyble_demo/service.py:25 | ran locally: 88, Grade B
- "Back on the brief, the score is 90 and the grade is A." | src/cyble_demo/service.py:25 | ran locally after setting F-01 to remediated
- "**Data:** 40 hosts, 14 leaked-login records on 9 accounts (names masked on the page) and 15 findings, dated as of 2026-12-15." | src/cyble_demo/fixtures.py:8 | tests/test_demo.py asserts the counts

## Not run

- The live lookup at crt.sh: it needs outside network and a domain of the reader's own.
- No live address exists for this project, so the Try it steps were run on a local server in Chromium.

## Pictures

Pending: docs/main.webp and docs/after.webp do not exist. With no live address, they would have to be taken from a local run.

## Unsure

- None.
