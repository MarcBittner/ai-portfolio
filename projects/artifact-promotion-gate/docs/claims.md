# Claims checked

- "A failed control keeps the release blocked." | src/promotion_gate/gate.py:215 | evaluate of ground-console and sensor-fusion gave blocked; no endpoint changes a control
- "It needs a control written down, a day limit set by severity and approval by the application security role." | src/promotion_gate/gate.py:139 | test_refusals and test_requester_cannot_approve passed
- "The limit: the list is short, and \"attackers reach it\" gets through." | src/promotion_gate/vexdraft.py:19 | by_rules on a note saying "attackers reach it. It is never called directly." gave not_affected
- "The limit: the server accepts a statement sent without any draft." | src/promotion_gate/api.py:126 | test_statement_plus_exception_promotes_then_expires calls accept_vex with no draft
- "7, 30 and 90 days" | src/promotion_gate/gate.py:11 | read the constants
- "14, 30 and 90 days" | src/promotion_gate/gate.py:12 | read the constants
- "The server keeps up to 200 sessions, and a restart clears them." | src/promotion_gate/api.py:19 | read the code

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
