# Claims and what was run to check them

Run on this code with Python 3.13 and Chromium, on a local server.

- "Three suppliers come back, with a note that 2 suppliers and $313,000 of spend were left out until approved." | src/mdmdesk/store.py:59 | called the tool in Chromium after the approvals: 3 rows, 2 suppliers and $313,000 left out
- "**Same tax ID joins, same name does not.**" | src/mdmdesk/mdm.py:26 | the two suppliers named Summit stayed apart in Chromium; pytest
- "The rule trusts the tax ID: in a test, an unrelated name with a matching ID joined the group without a warning." | src/mdmdesk/mdm.py:44 | added a record with another name and a tax ID already in use: names 28% alike, one group, no warning
- "**Totals say what they leave out.**" | src/mdmdesk/store.py:59 | spend tool before approval: 0 rows, 5 suppliers and $1,722,100 left out; after: 3 rows, 2 suppliers and $313,000
- "**The server checks the group on each call.**" | src/mdmdesk/store.py:43 | called a tool that is not listed for the person: refused, and logged
- "**Test results expire when access changes.**" | src/mdmdesk/store.py:79 | ran tests on CHG-120, released CHG-118, then tried CHG-120: refused as stale
- "If another change is released first, the old run is refused as stale." | src/mdmdesk/store.py:80 | same run as the line above, in Chromium
- "**Trial data needs a second person.**" | src/mdmdesk/store.py:83 | released CHG-120 as the author: refused; as quality assurance after a new run: released
- "The author cannot approve a change that touches it." | src/mdmdesk/store.py:83 | same run as the line above; released CHG-118 as the author: allowed

## Not run

- The live address: this network refuses it. The Try it steps were done on a local server from the same code.
- The build of the `Dockerfile`: not tried. The commands under Run it were run.
- The evidence file was not downloaded in the browser. A test in `tests/test_desk.py` covers it.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing left in the README.
