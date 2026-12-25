# Claims

- "Code works out the answer itself." | src/gate/domain.py:76 | pressed Run it on four cases, local server
- "Text rules find the fault in the evidence; a proposal must match their cause, environment, urgency, action and cited lines." | src/gate/domain.py:103 | python -m gate.evaluate: 11/11
- "Cited evidence has to exist." | src/gate/domain.py:114 | bad proposal invented-signal rejected
- "A proposal citing a line number that is not in the alert is rejected." | src/gate/domain.py:114 | same
- "Urgency follows the customer's contract tier." | src/gate/domain.py:70 | Run it on oom-crashloop (p2), pull-failure (p3), terraform-destroy (p1)
- "A rejected model answer is not used." | src/gate/engine.py:46 | tests/ with the stub gateway, 16 passed
- "**Bad proposals:** six wrong answers written by hand, to try against the checks." | src/gate/domain.py:140 | counted BAD_PROPOSALS
- "**State:** one audit list shared by all visitors." | src/gate/api.py:18 | read /api/audit, no filter by visitor

## Not run

- Try it on a live address: there is none (the demo is offline). The steps were run against a local server in headless Chromium.
- Nothing in Run it: the commands were run in a copy of the folder.

## Pictures

- Pending.

## Unsure

- Nothing listed.
