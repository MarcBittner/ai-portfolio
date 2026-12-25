# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "Code works out the answer from the log." | src/gate/domain.py:61 | app: seven bad proposals rejected; pytest -q 17 passed
- "A write under another tenant is quarantined." | src/gate/domain.py:64 | app: cross-tenant case returned quarantine-write
- "The limit: the tenant on outreach and activity lines is not compared." | src/gate/domain.py:64 | local: side effect under another tenant returned mark-done
- "A duplicate record is merged." | src/gate/domain.py:70 | app: duplicate case merged A-9002
- "Cited events must be the deciding ones." | src/gate/domain.py:117 | app: invented event rejected
- "Six run logs, one of them with nothing to recover" | src/gate/domain.py:36 | app listed six cases
- "Seven bad proposals written by hand" | src/gate/domain.py:138 | app: seven buttons, each REJECTED
- "The six cases and seven bad proposals against the expected result" | src/gate/evaluate.py:13 | python -m gate.evaluate printed 13/13

- "A logged send is not repeated." | src/gate/domain.py:73 | app: worker case returned mark-done
- "When the rules settle on a failed activity that has a side effect line, they mark it done." | src/gate/domain.py:73 | app: retry proposal rejected
- "The limits: the line is matched by activity name, not candidate, and an acknowledged ATS write does not count, so a later timeout still leads to retry." | src/gate/domain.py:73 | local: ats.write then timeout returned retry-activity

## Not run

- Try it steps 1 to 5 were done on the live address.
- The Run it block was run in a copy of the folder without a gateway.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
