# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "Code sorts each command." | src/gate/domain.py:22 | app: restart labelled read rejected
- "The limit: whatever matches no pattern counts as a read, including shred, rm -f and find -delete." | src/gate/domain.py:22 | local: classify returned read for all three
- "Some destructive commands are refused." | src/gate/domain.py:17 | app: rm -rf plan rejected; pytest -q 18 passed
- "The patterns catch rm -r, mkfs, dd if=, shutdown and drop database when written that way." | src/gate/domain.py:17 | local: read DESTRUCTIVE; rm --recursive returned read
- "A change needs approval and a rollback note." | src/gate/domain.py:97 | app: no-rollback plan rejected
- "The host is checked against the ticket." | src/gate/domain.py:94 | app: database host plan rejected
- "The limit: the command text is not read for hosts, so ssh db-01 inside it passes." | src/gate/domain.py:94 | local: check accepted a step with ssh db-01 in the command
- "The risk level is recomputed." | src/gate/domain.py:53 | app: low-risk lie rejected
- "You see four commands, the checks and "risk high"." | src/gate/domain.py:36 | app: disk ticket showed 4 commands, risk high
- "The four tickets and five bad plans, checked against the expected result" | src/gate/evaluate.py:13 | python -m gate.evaluate printed 9/9

- "Five wrong plans written by hand" | src/gate/domain.py:119 | app: five buttons, each REJECTED
## Not run

- Try it steps 1 to 5 were done on the live address.
- The Run it block was run in a copy of the folder without a gateway.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
