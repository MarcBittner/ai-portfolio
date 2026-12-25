# Claims for review

## Bold claims

- "Test setup is checked before software is blamed." | src/readiness/analysis.py:72 | local run: S02 gave map version difference, S03 pass rule, S01 excluded the simulation; read that noise and regression steps do not set the suggestion
- "The server refuses a reported pass that the investigation does not suggest." | src/readiness/analysis.py:136 | live demo: pass on S01 refused, fail recorded; tests pass
- "Each investigation step shows its query and rows." | src/readiness/analysis.py:77 | live demo: opened the latency query and its three rows
- "Code checks the model's note." | src/readiness/brief.py:24 | stub drafts "is totally safe" and "seventy times" were accepted; tests reject a missing P1, "is safe" and an unknown number

## Numbers

- "Press **Reset demo data**, then the "Investigate S01" button." | src/readiness/static/app.js:25 | ran the step on the live address
- "Open **Query and rows** under the latency question: simulation assumed 80 ms and the vehicle measures 150 ms." | src/readiness/db.py:64 | ran the step on the live address: 80 and 150
- "Leave **Outcome** on **pass**, type a **Reason** of at least 15 characters and press **Record outcome**." | src/readiness/analysis.py:141 | read the check

- "P1 is 15 or more." | src/readiness/analysis.py:161 | read the thresholds

## Not run

- Nothing. Try it steps 1 to 5 were run on the live address (the note came from a small fallback model); install and tests in a copy of the folder.

## Pictures

- pending

## Unsure

- None.
