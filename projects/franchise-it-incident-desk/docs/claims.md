# Claims

- "The model proposes and code decides." | src/gate/domain.py:81 | six bad proposals were rejected in the browser; stubbed reply equal to the code's answer was accepted
- "A model proposal that differs on one of them is not used." | src/gate/engine.py:56 | test_bad_proposals_rejected: 6 cases
- "So the model cannot improve the result, and it reads facts already set on the ticket, not free text." | src/gate/domain.py:52 | read truth(): it uses the ticket's fields only; a proposal is accepted only when equal
- "Who gets told is checked too." | src/gate/domain.py:66 | pressed the phishing bad proposal: rejected on franchisee communication
- "A resolved ticket opens nothing." | src/gate/engine.py:40 | ran "Ticket already resolved": No change proposed
- "The model is not asked." | src/gate/engine.py:40 | read: run returns before the model call
- "Repeat faults need a problem record." | src/gate/domain.py:70 | printer ticket with 3 earlier: problem record required
- "A missing model does not stop triage." | src/gate/engine.py:64 | pressed Ask the model first with no gateway: code's answer with a note; stubbed reply [1] gave the same
- "Some malformed replies, such as null content, are not handled and the run fails." | src/gate/engine.py:24 | stubbed reply with null content gave status 500
- "The last 50 approvals and rejections" | src/gate/api.py:111 | read: the list is cut to the last 50
- "state is in memory and the audit list is shared by all visitors." | src/gate/api.py:19 | read: one module level list
- "Impact is 3 at 25% or more of 180 locations" | src/gate/domain.py:55 | read
- "After 200 stored runs, run ids repeat, so an approval can land on a newer visitor's run." | src/gate/api.py:61 | second reader: approved the printer run and the audit row named the POS ticket

## Not run

- Live address: none. scripts/not-live-demos.txt lists this project as taken down on 2026-12-20. Steps 1 to 5 were run in a local browser.

## Pictures

Pending.

## Unsure

None.
