# Claims

App: `uvicorn fleetdesk.api:app` on a local port, driven in Chromium. Extra cases with short Python scripts against the same code.

- "A fix may not take too much of a group out of service." | src/fleetdesk/desk.py:77, tests/test_core.py:30 | drain for INC-101 refused at 50%, cordon for INC-104 refused at 33%; both worked after the other machines returned
- "Before a step that takes a machine away, the server counts the machines that would be out and refuses above 25%." | src/fleetdesk/desk.py:7, src/fleetdesk/desk.py:77 | same steps; the message says limit 25%
- "Steps run in order." | src/fleetdesk/desk.py:72, tests/test_core.py:39 | pressed Apply on the drain first: refused, requeue must be applied first
- "Each score can be checked by hand." | src/fleetdesk/triage.py:60 | INC-101: 12 of 12 for the link, 3 of 10 for the software bug, shown as 100% and 30%
- "A weak cause is not presented as fact to the customer." | src/fleetdesk/desk.py:102, src/fleetdesk/desk.py:103 | left two signals in INC-101: score 50%, the update says the cause is still being confirmed
- "Limit: the five samples score 100%, so this was tried by removing signals in code." | src/fleetdesk/triage.py:54 | ranked the five incidents: each leading cause scores 1.0
- "It is refused again: half of the group would be out of service, and the limit is 25%." | src/fleetdesk/desk.py:80 | read on the page: 50% of nodes out of service (limit 25%)
- "Old checkpoints: a requeue is refused when the last checkpoint is more than 30 minutes old." | src/fleetdesk/desk.py:83 | set the job's checkpoint to 45 minutes in Python: refused

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
