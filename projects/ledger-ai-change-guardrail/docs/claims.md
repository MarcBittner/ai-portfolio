# Claims

Run on a local copy with `uvicorn gate.api:app`, a stand-in model gateway and a headless browser.

- "You see 2 blocked, 2 for review and 1 in the fast lane." | src/gate/domain.py:115 | pressed Run it on a local copy; summary read block 2, review 2, fast lane 1
- "Code works out the lane from stated facts." | src/gate/domain.py:59 | ran all four cases with no gateway
- "A model proposal must match the code's lane and rules." | src/gate/domain.py:98 | stand-in proposed review for the irreversible migration; rejected
- "Some extra fields the model adds are not checked, and still appear in the proposal marked verified." | src/gate/engine.py:53 | stand-in added "note": "merge anyway" to a correct proposal; accepted and kept in the proposal
- "Next steps name the rules that fired." | src/gate/domain.py:124 | pressed Run it; each plan line named its rule or said no rule fired
- "The audit table shows the time, case, decision and step count, not the rules." | src/gate/static/index.html:64 | read the table script
- "A plain-text reply is set aside." | src/gate/engine.py:63 | stand-in replied "hello": code answer shown; null content and rules [1,"x"] gave HTTP 500
- "After 200 runs, run ids repeat and the audit can name the wrong case." | src/gate/api.py:60 | read run creation
- "Review a migration, a money path or more than 400 lines." | src/gate/domain.py:69 | read fired and route
- "Every case and bad proposal, scored offline" | src/gate/evaluate.py:12 | ran python -m gate.evaluate: 9/9, gate=pass

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
